import pytest


@pytest.fixture(autouse=True)
def custom(request):
    # The recorder has to be there before Home Assistant is.
    if "recorder_mock" in request.fixturenames:
        request.getfixturevalue("recorder_mock")
    request.getfixturevalue("enable_custom_integrations")
