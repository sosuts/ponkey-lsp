from typing import List, NamedTuple

from lark import Lark, UnexpectedInput


class DiagnosticResult(NamedTuple):
    line: int
    start_col: int
    end_col: int
    message: str
    severity: str  # "Error", "Warning"


class SimpleParser:
    def __init__(self, grammar):
        self._parser = Lark(grammar, start="start", parser="lalr")

    def validate(self, source_code: str) -> List[DiagnosticResult]:
        # チュートリアル用コメント:このメソッドは簡易的な構文チェックを行う
        # 規則:変数代入は数字のみ許可(例:x=10)
        # 規則:print関数はprint(x)の形式を許可
        # 規則:#で始まる行はコメントとして無視
        diagnostics: List[DiagnosticResult] = []
        lines = source_code.splitlines()

        for i, line in enumerate(lines):
            # 行をそのまま扱いつつ先頭末尾の空白を取り除いたものを解析に使う
            stripped_line = line.strip()

            # 空行は無視
            if not stripped_line:
                continue

            # コメント行は無視
            if stripped_line.startswith("#"):
                continue

            try:
                # Larkで1行ずつ構文解析
                self._parser.parse(line)
            except UnexpectedInput as err:
                # エラー位置は1-basedの列番号
                start_col = (
                    max(0, err.column - 1) if err.column else line.find(stripped_line)
                )
                end_col = max(start_col + 1, start_col + len(stripped_line))
                diagnostics.append(
                    DiagnosticResult(
                        line=i,
                        start_col=start_col,
                        end_col=end_col,
                        message="構文エラー:代入(x=10)またはprint(x)の形式を期待",
                        severity="Error",
                    )
                )

        # 見つかった診断結果を返す
        return diagnostics
