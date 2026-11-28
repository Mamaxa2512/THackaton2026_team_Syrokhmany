import logging

import pytest
from httpx import AsyncClient

from tests.auth.helpers import sign_in
from tests.support import FakeEmailSender
from tests.utils import assert_response


async def test_sign_in_codes_and_session_tokens_never_reach_the_logs(
    client: AsyncClient,
    email_sender: FakeEmailSender,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG):
        response = await sign_in(client, email_sender)

    assert_response(response, 201)
    code = email_sender.last_code()
    token = client.cookies.get("session")
    assert code not in caplog.text
    assert token is not None
    assert token not in caplog.text
