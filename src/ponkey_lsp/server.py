"""
Ponkey言語用LSPサーバー
pygls v2を使用した簡易診断サーバー
"""

import logging
import os

from lsprotocol import types
from pygls.lsp.server import LanguageServer
from pygls.workspace import TextDocument

from .simple_parser import SimpleParser


class PublishDiagnosticServer(LanguageServer):
    """Ponkey用の簡易診断サーバー"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # ドキュメントURIごとに(version,diagnostics)を保持する辞書
        self.diagnostics: dict = {}
        # 既存の簡易パーサーを利用できるように保持
        with open("src/ponkey_lsp/grammar.lark", "r", encoding="utf-8") as grammar_file:
            grammar = grammar_file.read()
        self.parser = SimpleParser(grammar)

    def parse(self, document: TextDocument) -> None:
        """ドキュメントを解析して診断を生成する"""
        diagnostics: list[types.Diagnostic] = []

        results = self.parser.validate(document.source)
        for result in results:
            severity = (
                types.DiagnosticSeverity.Error
                if result.severity == "Error"
                else types.DiagnosticSeverity.Warning
            )
            diagnostics.append(
                types.Diagnostic(
                    message=result.message,
                    severity=severity,
                    range=types.Range(
                        start=types.Position(
                            line=result.line, character=result.start_col
                        ),
                        end=types.Position(line=result.line, character=result.end_col),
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
    if os.getenv("PONKEY_LSP_DEBUGPY") in {"1", "true", "True"}:
        import debugpy

        host = os.getenv("PONKEY_LSP_DEBUGPY_HOST", "127.0.0.1")
        port = int(os.getenv("PONKEY_LSP_DEBUGPY_PORT", "5678"))
        logging.info("debugpy listen: %s:%s", host, port)
        debugpy.listen((host, port))
        if os.getenv("PONKEY_LSP_DEBUGPY_WAIT") in {"1", "true", "True"}:
            logging.info("debugpy wait_for_client...")
            debugpy.wait_for_client()
    server.start_io()


if __name__ == "__main__":
    main()
