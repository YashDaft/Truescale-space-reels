"""The pipeline as a LangGraph graph.

    research -> fact_sheet -> write -> storyboard -> verify --(all pass)--> render -> check_frames -> review -> publish
                               ^           ^            |
                               |           +-(drawing)--+  (verify can also drop failing lines, then storyboard)
                               +----(rewrite lines)-----+
    review --(your notes)--> write
    Any step that gives up sets status "stopped": research and fact sheet end the run;
    later steps go to review, so you see what went wrong.
"""

from functools import partial

from langgraph.graph import END, START, StateGraph

from agents.publish import publish, review
from agents.render import check_frames, render
from agents.research import research
from agents.state import ReelState
from agents.verify import verify
from agents.writing import make_storyboard, plan_facts, write


def stopped(state: dict) -> bool:
    return state.get("status") == "stopped"


def build_graph(models, open_tools, renderer, settings) -> StateGraph:
    graph = StateGraph(ReelState)
    graph.add_node("research", partial(research, models=models, open_tools=open_tools))
    graph.add_node("fact_sheet", partial(plan_facts, models=models))
    graph.add_node("write", partial(write, models=models))
    graph.add_node("storyboard", partial(make_storyboard, models=models, renderer=renderer))
    graph.add_node("verify", partial(verify, models=models, settings=settings))
    graph.add_node("render", partial(render, renderer=renderer, settings=settings))
    graph.add_node("check_frames", partial(check_frames, models=models, renderer=renderer))
    graph.add_node("review", review)
    graph.add_node("publish", publish)

    graph.add_edge(START, "research")
    graph.add_conditional_edges("research", lambda s: END if stopped(s) else "fact_sheet")
    graph.add_conditional_edges("fact_sheet", lambda s: END if stopped(s) else "write")
    graph.add_conditional_edges("write", lambda s: "review" if stopped(s) else "storyboard")
    graph.add_conditional_edges("storyboard", lambda s: "review" if stopped(s) else "verify")
    graph.add_conditional_edges("verify", lambda s: s["route"])
    graph.add_conditional_edges("render", lambda s: "review" if stopped(s) else "check_frames")
    graph.add_edge("check_frames", "review")
    graph.add_conditional_edges(
        "review",
        lambda s: "publish" if s["review"]["approved"] else ("write" if s["review"]["notes"] else END),
    )
    graph.add_edge("publish", END)
    return graph
