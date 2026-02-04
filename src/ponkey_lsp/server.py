"""
Ponkey言語用LSPサーバー
pygls v2を使用した簡易診断サーバー
"""

import logging
import re

from lsprotocol import types
from pygls.lsp.server import LanguageServer
from pygls.workspace import TextDocument

from .simple_parser import SimpleParser

# 正規表現パターン:代入(数字のみ)、代入(任意)、print文
ASSIGN_NUMBER = re.compile(r"^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*([0-9]+)\s*$")
ASSIGN_ANY = re.compile(r"^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(.+)\s*$")
PRINT_RE = re.compile(r"^\s*print\s*\([a-zA-Z0-9_]+\)\s*$")


class PublishDiagnosticServer(LanguageServer):
    """Ponkey用の簡易診断サーバー"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # ドキュメントURIごとに(version,diagnostics)を保持する辞書
        self.diagnostics: dict = {}
        # 既存の簡易パーサーを利用できるように保持
        self.parser = SimpleParser()

    def parse(self, document: TextDocument) -> None:
        """ドキュメントを解析して診断を生成する"""
        diagnostics: list[types.Diagnostic] = []

        for idx, line in enumerate(document.lines):
            text = line
            stripped = text.strip()

            # 空行やコメントは無視
            if not stripped or stripped.startswith("#"):
                continue

            # 右辺が数字の代入は許可
            if ASSIGN_NUMBER.match(text):
                continue

            # 代入だが右辺が数字でない場合はエラーを追加
            m_any = ASSIGN_ANY.match(text)
            if m_any is not None:
                rhs = m_any.group(2).strip()
                if not re.fullmatch(r"[0-9]+", rhs):
                    diagnostics.append(
                        types.Diagnostic(
                            message="右辺は数字でなければなりません",
                            severity=types.DiagnosticSeverity.Error,
                            range=types.Range(
                                start=types.Position(line=idx, character=0),
                                end=types.Position(line=idx, character=len(text) - 1),
                            ),
                        )
                    )
                continue

            # print(...)は許可
            if PRINT_RE.match(text):
                continue

            # 上記に該当しない行は構文エラーとして報告
            diagnostics.append(
                types.Diagnostic(
                    message="構文エラー:代入(x=10)またはprint(x)を期待",
                    severity=types.DiagnosticSeverity.Error,
                    range=types.Range(
                        start=types.Position(line=idx, character=0),
                        end=types.Position(line=idx, character=len(text) - 1),
                    ),
                )
            )

        # documentのversionと共に辞書へ保存
        self.diagnostics[document.uri] = (document.version, diagnostics)


# サーバーインスタンスを生成
server = PublishDiagnosticServer("ponkey-server", "v0.1")


@server.feature(types.TEXT_DOCUMENT_DID_OPEN)
def did_open(ls: PublishDiagnosticServer, params: types.DidOpenTextDocumentParams):
    """ファイルを開いたときにparseして診断をpublishする"""
    doc = ls.workspace.get_text_document(params.text_document.uri)
    ls.parse(doc)

    for uri, (version, diagnostics) in ls.diagnostics.items():
        ls.text_document_publish_diagnostics(
            types.PublishDiagnosticsParams(
                uri=uri, version=version, diagnostics=diagnostics
            )
        )


@server.feature(types.TEXT_DOCUMENT_DID_CHANGE)
def did_change(ls: PublishDiagnosticServer, params: types.DidChangeTextDocumentParams):
    """ファイルが変更されたときもparseしてpublishする"""
    doc = ls.workspace.get_text_document(params.text_document.uri)
    ls.parse(doc)

    for uri, (version, diagnostics) in ls.diagnostics.items():
        ls.text_document_publish_diagnostics(
            types.PublishDiagnosticsParams(
                uri=uri, version=version, diagnostics=diagnostics
            )
        )


def main() -> None:
    """サーバーを標準入出力モードで起動する"""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    server.start_io()


if __name__ == "__main__":
    main()
