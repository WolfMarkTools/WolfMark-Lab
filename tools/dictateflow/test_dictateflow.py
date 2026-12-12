import os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from dictateflow import analyse, clean_sentence, format_transcript, transcribe

SPOKEN = ("um so the checkout button does nothing when I tap it. "
          "first I open the cart, then I tap pay, finally the spinner shows. "
          "It should show the confirmation page but instead nothing happens. "
          "This is on mobile Safari only I think.")

class TestDictateFlow(unittest.TestCase):
    def test_clean_sentence_filler(self):
        self.assertEqual(clean_sentence("um, like, the page broke"), "The page broke.")
        self.assertEqual(clean_sentence("already clean."), "Already clean.")

    def test_analyse_kinds(self):
        kinds = [i["kind"] for i in analyse(SPOKEN)]
        self.assertEqual(kinds[0], "summary")
        self.assertIn("step", kinds)
        self.assertIn("expected", kinds)
        self.assertIn("actual", kinds)

    def test_bug_template(self):
        md = format_transcript(SPOKEN, "bug")
        self.assertIn("**Summary:**", md)
        self.assertIn("1. I open the cart.", md)
        self.assertIn("2. I tap pay.", md)
        self.assertIn("## Expected behaviour", md)
        self.assertIn("## Actual behaviour", md)
        self.assertNotIn("um so", md.lower())

    def test_ticket_template(self):
        md = format_transcript(SPOKEN, "ticket")
        self.assertTrue(md.startswith("# Ticket:"))
        self.assertIn("- [ ]", md)  # acceptance checklist from expected sentence

    def test_prompt_template(self):
        md = format_transcript(SPOKEN, "prompt")
        self.assertIn("## Please", md)
        self.assertIn("1. I open the cart.", md)

    def test_bug_renders_all_expected_and_actual(self):
        # Regression (P2): only the first expected/actual statement was
        # rendered; later ones vanished entirely.
        text = ("the export button is broken. first I open reports, then I click export. "
                "It should download a csv file. It should also include the date range. "
                "But instead nothing happens. But the page freezes afterwards.")
        md = format_transcript(text, "bug")
        self.assertIn("download a csv", md)
        self.assertIn("include the date range", md)
        actual_section = md.split("## Actual behaviour")[1]
        self.assertIn("nothing happens", actual_section)
        self.assertIn("page freezes", actual_section)

    def test_ticket_keeps_steps_with_expectations(self):
        # Regression (P2): steps were dropped from Context whenever an
        # expected-behaviour sentence existed.
        md = format_transcript(SPOKEN, "ticket")
        ctx = md.split("## Acceptance criteria")[0]
        self.assertIn("1. I open the cart.", ctx)
        self.assertIn("2. I tap pay.", ctx)
        self.assertIn("- [ ]", md)  # acceptance still from expectations

    def test_engine_command_quoted_path_with_spaces(self):
        # Regression (P2): split() broke quoted engine paths with spaces.
        with tempfile.TemporaryDirectory() as d:
            sub = Path(d) / "my engines"; sub.mkdir()
            fake = sub / "fake engine"
            fake.write_text('#!/bin/sh\nprintf "%s" "the login page crashes when I submit."\n')
            fake.chmod(0o755)
            text = transcribe(f'"{fake}"', "a.wav")
            self.assertIn("login page crashes", text)

    def test_engine_missing_path_binary_clear_error(self):
        # Regression (P2 companion): a slash-path missing binary raised
        # a raw FileNotFoundError instead of a clear RuntimeError.
        with self.assertRaises(RuntimeError) as cm:
            transcribe("/nonexistent dir/engine -f", "a.wav")
        self.assertIn("not found", str(cm.exception))

    def test_unknown_template(self):
        with self.assertRaises(ValueError):
            format_transcript("hello", "nope")

    def test_transcribe_missing_engine_clear_error(self):
        with self.assertRaises(RuntimeError) as cm:
            transcribe("definitely-not-a-real-binary-xyz -f", "a.wav")
        self.assertIn("not found on PATH", str(cm.exception))

    def test_transcribe_with_fake_engine(self):
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / "fakeengine"
            fake.write_text('#!/bin/sh\n# ignore args, emit a transcript\nprintf "%s" "the login page crashes when I submit. first I enter details, then I press login. it should log me in but instead it shows an error."\n')
            fake.chmod(0o755)
            text = transcribe(str(fake), "a.wav")
            md = format_transcript(text, "bug")
            self.assertIn("## Steps to reproduce", md)
            self.assertIn("1. I enter details.", md)

if __name__ == "__main__": unittest.main()
