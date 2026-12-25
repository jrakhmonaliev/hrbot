from aiogram.fsm.state import State, StatesGroup


class SurveyStates(StatesGroup):
    choosing_language = State()
    choosing_branch = State()
    confirm_branch = State()
    answering = State()
    reviewing = State()
