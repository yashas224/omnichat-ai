from omnichat_ai.agent.state.agent_state import MessagesState

def sanity_check(state: MessagesState):
    if state["sanity_Result"]:
        return state["flow"]
    else:
        return "blocked"

