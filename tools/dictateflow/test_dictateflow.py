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
