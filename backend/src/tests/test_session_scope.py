"""The request session must end before the response is sent."""

from fastapi.params import Depends

from app.core.dependencies import SessionDep


def test_session_dependency_is_closed_before_the_response() -> None:
    dependency = SessionDep.__metadata__[0]
    assert isinstance(dependency, Depends)
    assert dependency.scope == "function"
