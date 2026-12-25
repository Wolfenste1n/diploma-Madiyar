"""Dialogue state machine (see docs/07, section 7.7).

The model never changes the state. Code raises an event and this table decides
the next state; an event that is not allowed in the current state is an error.
"""

from __future__ import annotations

from enum import StrEnum


class State(StrEnum):
    NEW = "New"
    COLLECTING = "Collecting"
    CONFIRMING = "Confirming"
    HANDOFF = "Handoff"
    SILENT = "Silent"
    DONE = "Done"
    CLOSED = "Closed"


class Event(StrEnum):
    GREETED = "greeted"
    FIELD_EXTRACTED = "field_extracted"
    ALL_REQUIRED_PRESENT = "all_required_present"
    CONFIRMED = "confirmed"
    CORRECTED = "corrected"
    HANDOFF = "handoff"
    MANAGER_RELEASED = "manager_released"
    MANAGER_CLOSED = "manager_closed"
    NO_REPLY = "no_reply"
    CUSTOMER_REPLIED = "customer_replied"
    FOLLOWUP_EXPIRED = "followup_expired"
    CALLED_AFTER_DONE = "called_after_done"
    BACK_TO_DONE = "back_to_done"
    CANCELLED = "cancelled"


TRANSITIONS: dict[tuple[State, Event], State] = {
    (State.NEW, Event.GREETED): State.COLLECTING,
    (State.NEW, Event.HANDOFF): State.HANDOFF,
    (State.COLLECTING, Event.FIELD_EXTRACTED): State.COLLECTING,
    (State.COLLECTING, Event.ALL_REQUIRED_PRESENT): State.CONFIRMING,
    (State.COLLECTING, Event.HANDOFF): State.HANDOFF,
    (State.COLLECTING, Event.NO_REPLY): State.SILENT,
    (State.CONFIRMING, Event.CONFIRMED): State.DONE,
    (State.CONFIRMING, Event.CORRECTED): State.COLLECTING,
    (State.CONFIRMING, Event.HANDOFF): State.HANDOFF,
    (State.CONFIRMING, Event.NO_REPLY): State.SILENT,
    (State.COLLECTING, Event.CANCELLED): State.CLOSED,  # "Отмените, уже купил"
    (State.CONFIRMING, Event.CANCELLED): State.CLOSED,
    (State.HANDOFF, Event.MANAGER_RELEASED): State.COLLECTING,
    (State.HANDOFF, Event.MANAGER_CLOSED): State.DONE,
    # The request is accepted, then the customer asks for a person: silent until the manager gives the chat back.
    (State.DONE, Event.CALLED_AFTER_DONE): State.HANDOFF,
    (State.HANDOFF, Event.BACK_TO_DONE): State.DONE,
    # A manager may also close a chat the agent is still handling (spam, duplicate, solved by phone).
    (State.NEW, Event.MANAGER_CLOSED): State.CLOSED,
    (State.COLLECTING, Event.MANAGER_CLOSED): State.CLOSED,
    (State.CONFIRMING, Event.MANAGER_CLOSED): State.CLOSED,
    (State.SILENT, Event.MANAGER_CLOSED): State.CLOSED,
    (State.SILENT, Event.CUSTOMER_REPLIED): State.COLLECTING,
    (State.SILENT, Event.FOLLOWUP_EXPIRED): State.CLOSED,
}

FINAL_STATES = {State.DONE, State.CLOSED}
ACTIVE_STATES = {State.NEW, State.COLLECTING, State.CONFIRMING, State.HANDOFF, State.SILENT}


class InvalidTransition(Exception):
    def __init__(self, state: State, event: Event) -> None:
        super().__init__(f"event '{event}' is not allowed in state '{state}'")
        self.state = state
        self.event = event


def next_state(state: State | str, event: Event) -> State:
    current = State(state)
    try:
        return TRANSITIONS[(current, event)]
    except KeyError:
        raise InvalidTransition(current, event) from None


def can(state: State | str, event: Event) -> bool:
    return (State(state), event) in TRANSITIONS
