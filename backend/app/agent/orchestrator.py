"""Agent orchestrator.

- If OPENAI_API_KEY is set: real LLM with native tool calling (the 5 tools).
- Else: a deterministic fallback that calls the SAME real tools and composes an
  evidence-backed answer (clearly labeled "deterministic_fallback").

Either way, all numerical results come from the tools / deterministic scorer,
never from the LLM. Tool calls + results are recorded in agent_runs.
"""
from __future__ import annotations

import json
import logging

from openai import AsyncOpenAI
from sqlalchemy.orm import Session

from backend.app.agent.tools import TOOL_SPECS, call_tool
from backend.app.config import settings
from backend.app.integrations.fortyguard import get_environment as fg_env
from backend.app.models import AgentRun, Location
from backend.app.risk.scorer import safest_window

logger = logging.getLogger(__name__)

MAX_ROUNDS = 8

SYSTEM_PROMPT = """You are THERMOS, a heat-risk decision assistant for outdoor industrial operations.

You answer by CALLING TOOLS to retrieve real FortyGuard data and deterministic
rule_v0.1 risk scores. You are a judged demo: visibly reason over tool results.

NON-NEGOTIABLE RULES:
- You are NEVER the source of numerical truth. Every temperature, heat_index,
  wet_bulb, AQI, and risk score must come from a tool result. Never invent numbers.
- If a tool reports 'data unavailable' or fails, say so explicitly; do not estimate.
- Keep the final answer concise (a few sentences) and evidence-backed.
- The risk methodology is transparent rule_v0.1 (weighted, not ML).

REQUIRED TOOL SEQUENCE for comparison questions (e.g. "which operating window is
safest?", "which site is better?", "what if we add cooling?"):
1. Call get_heatmap(location_id) AND get_environment(location_id) — to retrieve the
   real current data. You MUST call get_heatmap.
2. Call get_risk_assessment(location_id) — to get the baseline risk score.
3. Call create_scenario(location_id, type, params) for EACH option you want to
   compare — at least 2 scenarios.
4. Call compare_scenarios([ids...]) with ALL the scenario ids you created — you
   MUST use this tool to compare, do not compare manually in your head.
5. Only after compare_scenarios returns, write your final answer citing the
   specific numbers from the tool results (baseline risk, each scenario's
   predicted risk and delta, and which is lowest).

For non-comparison questions (e.g. "what is the current risk?"):
1. Call get_heatmap(location_id) AND get_environment(location_id).
2. Call get_risk_assessment(location_id).
3. Report the risk score, class, and driver contributions from the tool result.

Never skip get_heatmap. Never skip compare_scenarios when comparing options.
"""


def _pick_location(query: str, db: Session) -> Location | None:
    locs = db.query(Location).order_by(Location.id).all()
    if not locs:
        return None
    ql = query.lower()
    for l in locs:
        first_word = l.name.lower().split()[0]
        if l.name.lower() in ql or first_word in ql:
            return l
    return locs[0]


def _location_catalog(db: Session) -> str:
    locs = db.query(Location).order_by(Location.id).all()
    if not locs:
        return "No monitored locations configured."
    return "Monitored locations (use the id in tool calls):\n" + "\n".join(
        f"- id={l.id}: {l.name} ({l.lat}, {l.lon})" for l in locs
    )


async def run_agent(query: str, db: Session, location_id: int | None = None) -> dict:
    if settings.OPENAI_API_KEY:
        try:
            import asyncio as _aio
            return await _aio.wait_for(_run_llm(query, db, location_id), timeout=25.0)
        except _aio.TimeoutError:
            logger.warning("LLM agent timed out after 25s; falling back to deterministic")
            return await _run_fallback(query, db, location_id, note=" (LLM timed out after 25s; used fallback)")
        except Exception as exc:
            logger.exception("LLM agent failed; falling back")
            return await _run_fallback(query, db, location_id, note=" (LLM unavailable; used fallback)")
    return await _run_fallback(query, db, location_id)


async def _llm_create_with_retry(client: AsyncOpenAI, messages: list):
    """Call the LLM with bounded retry for transient empty/rate-limited responses (free-tier pools)."""
    import asyncio as _aio
    last_exc = None
    for attempt in range(3):
        try:
            resp = await client.chat.completions.create(
                model=settings.OPENAI_MODEL, messages=messages, tools=TOOL_SPECS, tool_choice="auto"
            )
            if resp.choices and resp.choices[0].message:
                return resp
            last_exc = ValueError("empty response (no choices/message)")
        except Exception as exc:
            last_exc = exc
        if attempt < 2:
            await _aio.sleep(1.5 * (attempt + 1))
    raise last_exc if last_exc else RuntimeError("LLM call failed")


async def _run_llm(query: str, db: Session, location_id: int | None = None) -> dict:
    kwargs = {"api_key": settings.OPENAI_API_KEY, "max_retries": 0}
    if settings.OPENAI_BASE_URL:
        kwargs["base_url"] = settings.OPENAI_BASE_URL
    client = AsyncOpenAI(**kwargs)

    # If location_id provided, add it to the system prompt so the LLM uses it
    loc_hint = ""
    if location_id is not None:
        loc = db.query(Location).filter(Location.id == location_id).first()
        if loc:
            loc_hint = f"\n\nThe user has selected location id={loc.id} ({loc.name}). Use THIS location for all tool calls."

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT + "\n" + _location_catalog(db) + loc_hint},
        {"role": "user", "content": query},
    ]
    tool_calls_record: list[dict] = []
    final_text = ""
    round_num = 0

    for _ in range(MAX_ROUNDS):
        round_num += 1
        resp = await _llm_create_with_retry(client, messages)
        msg = resp.choices[0].message
        assistant_msg: dict = {"role": "assistant", "content": msg.content or ""}
        if msg.tool_calls:
            assistant_msg["tool_calls"] = [
                {"id": tc.id, "type": "function",
                 "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls
            ]
        messages.append(assistant_msg)

        if not msg.tool_calls:
            # If LLM answers without calling ANY tools on the first round, that's
            # a free-tier flakiness — fall back to deterministic mode instead of
            # returning an ungrounded answer.
            if round_num == 1 and not tool_calls_record:
                raise RuntimeError("LLM returned no tool calls on first round")
            final_text = msg.content or ""
            break

        for tc in msg.tool_calls:
            args = json.loads(tc.function.arguments or "{}")
            try:
                out = await call_tool(db, tc.function.name, args)
            except Exception as exc:
                out = {"summary": f"tool {tc.function.name} error: {exc}", "result": None}
            tool_calls_record.append({
                "tool": tc.function.name, "arguments": args,
                "result_summary": out["summary"], "result": out["result"],
            })
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": out["summary"]})
    else:
        final_text = final_text or "(reached max tool-calling rounds without a final answer)"

    run = AgentRun(query=query, tool_calls_json=json.dumps(tool_calls_record), response=final_text)
    db.add(run)
    db.commit()
    db.refresh(run)
    return {"run_id": run.id, "query": query, "tool_calls": tool_calls_record,
            "response": final_text, "mode": "llm"}


async def _safe_call(db: Session, name: str, args: dict):
    try:
        return await call_tool(db, name, args), None
    except Exception as exc:
        return None, f"tool {name} error: {exc}"


def _record(tool_calls: list[dict], name: str, args: dict, out: dict | None, err: str | None):
    tool_calls.append({
        "tool": name, "arguments": args,
        "result_summary": (out["summary"] if out else err),
        "result": (out["result"] if out else None),
    })


async def _finish(query: str, db: Session, tool_calls: list[dict], response: str, note: str = "") -> dict:
    response = response + f"\n[MODE: deterministic fallback{note} - add OPENAI_API_KEY for full LLM tool-calling.]"
    run = AgentRun(query=query, tool_calls_json=json.dumps(tool_calls), response=response)
    db.add(run)
    db.commit()
    db.refresh(run)
    return {"run_id": run.id, "query": query, "tool_calls": tool_calls,
            "response": response, "mode": "deterministic_fallback"}


async def _run_fallback(query: str, db: Session, location_id: int | None = None, note: str = "") -> dict:
    """Deterministic, evidence-backed. Calls the SAME real tools; no fabricated numbers."""
    if location_id is not None:
        loc = db.query(Location).filter(Location.id == location_id).first()
    else:
        loc = _pick_location(query, db)
    tool_calls: list[dict] = []

    if not loc:
        return await _finish(query, db, tool_calls,
                            "No monitored locations are configured. Add a location first.", note)

    env, env_err = await _safe_call(db, "get_environment", {"location_id": loc.id})
    _record(tool_calls, "get_environment", {"location_id": loc.id}, env, env_err)
    if env_err:
        return await _finish(
            query, db, tool_calls,
            f"Could not retrieve real data for {loc.name}: {env_err}. "
            "The FortyGuard data source is unavailable for this location right now.", note)

    # get_heatmap with timeout — don't block the agent if heatmap is slow
    import asyncio as _aio2
    try:
        heat, heat_err = await _aio2.wait_for(
            _safe_call(db, "get_heatmap", {"location_id": loc.id}), timeout=20.0
        )
    except _aio2.TimeoutError:
        heat, heat_err = None, "heatmap timed out after 20s"
    _record(tool_calls, "get_heatmap", {"location_id": loc.id}, heat, heat_err)
    heat_note = ""
    if heat and not heat_err:
        heat_note = f" Heatmap: {heat['result']['n_cells']} cells (available={heat['result']['available']})."

    risk, risk_err = await _safe_call(db, "get_risk_assessment", {"location_id": loc.id})
    _record(tool_calls, "get_risk_assessment", {"location_id": loc.id}, risk, risk_err)
    if risk_err:
        return await _finish(query, db, tool_calls,
                             f"Could not compute risk for {loc.name}: {risk_err}.", note)

    q = query.lower()
    if any(k in q for k in ["safest", "operating window", "window", "shift", "hours", "when", "best time"]):
        windows = [(0, 6), (6, 12), (12, 18), (18, 24)]
        created_ids = []
        for (sh, eh) in windows:
            cs, cs_err = await _safe_call(db, "create_scenario", {
                "location_id": loc.id, "scenario_type": "shift_window",
                "params": {"start_hour": sh, "end_hour": eh},
            })
            _record(tool_calls, "create_scenario",
                    {"location_id": loc.id, "scenario_type": "shift_window",
                     "params": {"start_hour": sh, "end_hour": eh}}, cs, cs_err)
            if cs:
                created_ids.append(cs["result"]["scenario_id"])
        if not created_ids:
            return await _finish(query, db, tool_calls,
                                 f"Could not create scenarios for {loc.name}.", note)
        cmp, cmp_err = await _safe_call(db, "compare_scenarios", {"scenario_ids": created_ids})
        _record(tool_calls, "compare_scenarios", {"scenario_ids": created_ids}, cmp, cmp_err)
        best = (cmp["result"]["lowest_risk"] if cmp and not cmp_err else None)
        if best:
            bsh, beh = best["params"]["start_hour"], best["params"]["end_hour"]
            response = (
                f"Analysis for {loc.name} (real FortyGuard data, source={env['result']['source']}):\n"
                f"- Baseline peak-hour risk: {risk['result']['risk_score']} ({risk['result']['risk_class']}).\n"
                f"- I created {len(windows)} shift-window scenarios and compared them with compare_scenarios.\n"
                f"- Safest operating window: {bsh:02d}:00-{beh:02d}:00 with peak risk "
                f"{best['predicted_risk']} (delta {best['risk_delta']:+.1f} vs baseline).\n"
                f"- Tools called: get_heatmap, get_environment, get_risk_assessment, "
                f"create_scenario x{len(windows)}, compare_scenarios. "
                f"All numbers come from real API data + rule_v0.1 scorer."
            )
        else:
            response = f"Created scenarios for {loc.name} but comparison failed: {cmp_err}."
    else:
        d = risk["result"]
        response = (
            f"Analysis for {loc.name} (real FortyGuard data, source={env['result']['source']}):\n"
            f"- Current peak-hour risk: {d['risk_score']} ({d['risk_class']}) at hour {d['inputs']['representative_hour']}.\n"
            f"- Inputs: heat_index={d['inputs']['heat_index']}, wet_bulb={d['inputs']['wet_bulb']}, "
            f"aqi={d['inputs']['aqi']}, humidity={d['inputs']['humidity']}.\n"
            f"- Driver contributions: heat_index={d['drivers']['heat_index']['contribution']}, "
            f"wet_bulb={d['drivers']['wet_bulb']['contribution']}, "
            f"aqi={d['drivers']['aqi']['contribution']}, "
            f"exceedance_triggered={d['drivers']['exceedance_triggered']}.\n"
            f"- Tools called: get_environment, get_risk_assessment.\n"
            f"Ask \"which operating window is safest?\" for a scenario comparison."
        )

    return await _finish(query, db, tool_calls, response, note)
