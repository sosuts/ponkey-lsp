from src.ponkey_lsp.simple_parser import SimpleParser

code = """
# エラーになる構文（赤波線が出ます）
name = "hello"
hello world
"""

parser = SimpleParser()
results = parser.validate(code)
for r in results:
    print(f"line={r.line}, col={r.start_col}-{r.end_col}, msg={r.message}")
