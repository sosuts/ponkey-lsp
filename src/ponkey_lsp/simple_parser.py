import re
from typing import List, NamedTuple


class DiagnosticResult(NamedTuple):
    line: int
    start_col: int
    end_col: int
    message: str
    severity: str  # "Error", "Warning"


class SimpleParser:
    def __init__(self):
        pass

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

            # ここで許可するパターンを定義する
            # 1.左辺=右辺で右辺が数字
            assignment = re.match(
                r"^[a-zA-Z_][a-zA-Z0-9_]*\s*=\s*[0-9]+$", stripped_line
            )
            # 2.print関数の呼び出し
            print_stmt = re.match(r"^print\s*\([a-zA-Z0-9_]+\)$", stripped_line)

            # どちらにも当てはまらなければエラーを記録
            if not assignment and not print_stmt:
                # インデントを考慮して実際の開始カラムを計算
                start_col = line.find(stripped_line)
                diagnostics.append(
                    DiagnosticResult(
                        line=i,
                        start_col=start_col,
                        end_col=start_col + len(stripped_line),
                        message="構文エラー:代入(x=10)またはprint(x)の形式を期待",
                        severity="Error",
                    )
                )

        # 見つかった診断結果を返す
        return diagnostics
