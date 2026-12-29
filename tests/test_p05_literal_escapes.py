import json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/novo'))
from repair_p05_literal_escapes import escape_invalid_backslashes

class EscapeTests(unittest.TestCase):
    def test_literal_math_backslash_preserved(self):
        raw=r'{"scientific_text":"Use \mathcal{X} and \alpha."}'
        text,changes=escape_invalid_backslashes(raw)
        self.assertEqual(json.loads(text)['scientific_text'],r'Use \mathcal{X} and \alpha.')
        self.assertEqual(len(changes),2)
    def test_valid_json_unchanged(self):
        raw=json.dumps({'text':'Newline\nTab\tQuote"Slash\\ Unicode α'})
        self.assertEqual(escape_invalid_backslashes(raw),(raw,[]))
    def test_unicode_escape_preserved(self):
        raw=r'{"text":"\u03b1"}'
        self.assertEqual(escape_invalid_backslashes(raw),(raw,[]))
    def test_invalid_unicode_escape_kept_literal(self):
        raw=r'{"text":"\unknown"}'
        text,_=escape_invalid_backslashes(raw)
        self.assertEqual(json.loads(text)['text'],r'\unknown')
if __name__=='__main__':unittest.main()
