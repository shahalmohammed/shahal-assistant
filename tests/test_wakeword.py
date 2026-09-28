import pytest

from shahal.audio.wakeword import match_wake_phrase


@pytest.mark.parametrize(
    "text, command",
    [
        ("Hey Shahal.", ""),
        ("Hey, Shahal!", ""),
        ("hey shahal open notepad", "open notepad"),
        ("Hey Shahal, open gmail.com please.", "open gmail.com please"),
        ("Hi Sahal what time is it?", "what time is it"),
        ("Okay Shaal, set a timer", "set a timer"),
        ("Hey Sha hal play music", "play music"),
        ("Heyshahal lock the computer", "lock the computer"),
    ],
)
def test_wakes(text, command):
    matched, rest = match_wake_phrase(text, "shahal")
    assert matched
    assert rest == command


@pytest.mark.parametrize(
    "text",
    [
        "Shall we go for lunch?",
        "Hey, shall we go?",
        "I told him hello yesterday",
        "Hey Rahul, come here",
        "",
    ],
)
def test_ignores_normal_speech(text):
    matched, _ = match_wake_phrase(text, "shahal")
    assert not matched
