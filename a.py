#!/usr/bin/env python3
import re
import subprocess
from collections import defaultdict
from pathlib import Path


def parse_s_expression(text):
    """シンプルなS-expressionパーサー - 親子関係を構築"""
    stack = [{"children": []}]  # ルートノード
    i = 0

    while i < len(text):
        if text[i] == "(":
            # ノード開始
            node = {"children": []}
            stack[-1]["children"].append(node)
            stack.append(node)
            i += 1
        elif text[i] == ")":
            # ノード終了
            if len(stack) > 1:
                stack.pop()
            i += 1
        else:
            # パース情報を抽出（簡易版）
            match = re.match(
                r"(\w+)\s+\[(\d+),\s*(\d+)\]\s*-\s*\[(\d+),\s*(\d+)\]", text[i:]
            )
            if match:
                node_type, sl, sc, el, ec = match.groups()
                # 最後に追加されたノードを更新
                node_data = {
                    "type": node_type,
                    "start": (int(sl), int(sc)),
                    "end": (int(el), int(ec)),
                    "children": [],
                }
                if stack[-1]["children"]:
                    stack[-1]["children"][-1] = node_data
                stack[-1] = node_data
                i += match.end()
            else:
                i += 1

    return stack[0]["children"]


def parse_to_html(file_path):
    # tree-sitter parse の結果を取得
    result = subprocess.run(
        ["tree-sitter", "parse", "-t", file_path], capture_output=True, text=True
    )

    print(f"[DEBUG] Parse result length: {len(result.stdout)}")
    print(f"[DEBUG] First 500 chars:\n{result.stdout[:500]}\n")

    # ファイルを読み込み
    with open(file_path) as f:
        code = f.read()

    # CSS スタイル定義（より明るい色）
    html = """<html>
<head>
<meta charset="UTF-8">
<style>
  body { font-family: 'Courier New', monospace; background: #ffffff; color: #000000; padding: 20px; }
  pre { background: #f5f5f5; padding: 100px 30px 30px 30px; border-radius: 5px; overflow-x: auto; margin-top: 30px; margin-bottom: 30px; }
  .line-no { color: #999999; margin-right: 15px; user-select: none; }
  .comment { color: #008000; font-weight: bold; }
  .string_literal { color: #d73a49; }
  .string_content { color: #d73a49; }
  .number_literal { color: #005cc5; font-weight: bold; }
  .identifier { color: #6f42c1; }
  .keyword { color: #0000ff; font-weight: bold; }
  .preproc_directive { color: #666666; }
  .preproc_arg { color: #666666; }
  .ERROR { background: #ffcccc; color: #cc0000; font-weight: bold; }
  .type_identifier { color: #0066cc; }
  .statement_identifier { color: #6f42c1; }
  .binary_expression { }
  .call_expression { }
  
  /* ホバーのスタイル */
  .token {
    position: relative;
    cursor: help;
    border-bottom: 1px dotted #ccc;
    transition: background-color 0.1s;
  }
  
  .token:hover {
    background-color: #fff3cd;
    border-bottom: 1px solid #ff9800;
  }
  
  /* ツールチップ */
  .tooltip {
    visibility: hidden;
    position: absolute;
    z-index: 1000;
    background-color: #333;
    color: #fff;
    text-align: left;
    padding: 8px 12px;
    border-radius: 4px;
    font-size: 12px;
    white-space: normal;
    bottom: 125%;
    left: 50%;
    transform: translateX(-50%);
    pointer-events: none;
    font-weight: normal;
    border: 1px solid #555;
    box-shadow: 0 4px 8px rgba(0, 0, 0, 0.3);
    max-width: 300px;
    line-height: 1.4;
  }
  
  .token:hover .tooltip {
    visibility: visible;
    animation: fadeIn 0.2s;
  }
  
  @keyframes fadeIn {
    from { opacity: 0; transform: translateX(-50%) translateY(5px); }
    to { opacity: 1; transform: translateX(-50%) translateY(0); }
  }
  
  /* ツールチップの矢印 */
  .tooltip::after {
    content: "";
    position: absolute;
    top: 100%;
    left: 50%;
    margin-left: -5px;
    border-width: 5px;
    border-style: solid;
    border-color: #333 transparent transparent transparent;
  }
</style>
</head>
<body>
<h2>{file}</h2>
<pre>"""

    html = html.replace("{file}", str(file_path))

    # S-expression を parse して位置情報を抽出
    pattern = r"\((\w+)\s+\[(\d+),\s*(\d+)\]\s*-\s*\[(\d+),\s*(\d+)\]"
    matches = re.finditer(pattern, result.stdout)

    # 位置情報をマップ
    highlights = []
    # 位置 → ハイライト のマッピング（高速ルックアップ用）
    position_map = defaultdict(list)

    for match in matches:
        node_type, start_line, start_col, end_line, end_col = match.groups()
        start_line, start_col, end_line, end_col = (
            int(start_line),
            int(start_col),
            int(end_line),
            int(end_col),
        )

        h = {
            "type": node_type,
            "start": (start_line, start_col),
            "end": (end_line, end_col),
        }
        highlights.append(h)
        # 開始位置でインデックス化
        position_map[(start_line, start_col)].append(h)

    print(f"[DEBUG] Found {len(highlights)} highlights")
    if highlights:
        print(f"[DEBUG] First few highlights:")
        for h in highlights[:5]:
            print(f"  {h}")

    # 位置情報をソートして、優先度付け（小さい範囲を優先）
    highlights.sort(key=lambda h: (h["start"], h["end"], h["type"]))

    # インデックス作成（親ノード → 含まれるノードのリスト）
    print("[INFO] インデックスを構築中...")
    parent_to_children = defaultdict(list)

    for i, h in enumerate(highlights):
        # この子が属する親を探す（最も小さい親）
        min_parent_size = float("inf")
        parent_idx = None

        for j, candidate in enumerate(highlights):
            if (
                candidate["start"] < h["start"]
                and candidate["end"] >= h["end"]
                and candidate != h
            ):
                size = (candidate["end"][0] - candidate["start"][0]) * 1000 + (
                    candidate["end"][1] - candidate["start"][1]
                )
                if size < min_parent_size:
                    min_parent_size = size
                    parent_idx = j

        if parent_idx is not None:
            parent_key = (
                highlights[parent_idx]["start"],
                highlights[parent_idx]["end"],
            )
            parent_to_children[parent_key].append(h)

    print(f"[INFO] インデックス完成: {len(parent_to_children)} 親ノード")

    # 各行を処理
    lines = code.split("\n")
    print(f"[INFO] HTML生成中（{len(lines)}行）...")
    for line_no, line in enumerate(lines):
        if line_no % 100 == 0:
            print(f"  進捗: {line_no}/{len(lines)}")

        html += f'<span class="line-no">{line_no + 1:3d}</span>'

        col_no = 0
        while col_no < len(line):
            char = line[col_no]

            # position_mapを使って高速ルックアップ（O(1)）
            active_highlight = None
            pos = (line_no, col_no)

            if pos in position_map:
                # 同じ位置に複数のハイライトがある場合は最小範囲を選択
                candidates = position_map[pos]
                min_size = float("inf")
                for h in candidates:
                    size = (h["end"][0] - h["start"][0]) * 1000 + (
                        h["end"][1] - h["start"][1]
                    )
                    if size < min_size:
                        min_size = size
                        active_highlight = h

            if active_highlight:
                start_line, start_col = active_highlight["start"]
                end_line, end_col = active_highlight["end"]
                node_type = active_highlight["type"]

                # ツールチップ情報を構築
                node_info = (
                    f"{node_type} [{start_line},{start_col}]-[{end_line},{end_col}]"
                )

                # 子ノード情報をキャッシュから取得
                parent_key = (active_highlight["start"], active_highlight["end"])
                children = parent_to_children.get(parent_key, [])[:4]

                children_info = ""
                if children:
                    children_info = "<br/>➤ Children: " + ", ".join(
                        [c["type"] for c in children]
                    )
                    # 全子ノード数（キャッシュ済み）
                    total_children = len(parent_to_children.get(parent_key, []))
                    if len(children) < total_children:
                        children_info += f", +{total_children - len(children)} more"

                tooltip_text = node_info + children_info

                html += f'<span class="token {node_type}" data-node-type="{node_type}" data-range="[{start_line},{start_col}]-[{end_line},{end_col}]">'
                html += f'<span class="tooltip">{tooltip_text}</span>'

                # このハイライト範囲内のすべての文字を処理
                current_line = line_no
                current_col = col_no

                while (current_line, current_col) < (end_line, end_col):
                    if current_line == line_no:
                        # 現在の行
                        if current_col < len(line):
                            char = line[current_col]
                            html += {"<": "&lt;", ">": "&gt;", "&": "&amp;"}.get(
                                char, char
                            )
                            current_col += 1
                        else:
                            break
                    else:
                        # 複数行のハイライトの場合は単純化
                        break

                html += "</span>"
                col_no = current_col
            else:
                # HTML エスケープ
                html += {"<": "&lt;", ">": "&gt;", "&": "&amp;"}.get(char, char)
                col_no += 1

        html += "\n"

    html += """</pre>

<script>
// ホバーされたノードをハイライト（同じタイプのため）
document.querySelectorAll('.token').forEach(token => {
  token.addEventListener('mouseenter', function() {
    const nodeType = this.dataset.nodeType;
    const range = this.dataset.range;
    
    // 同じタイプのすべてのトークンをハイライト
    document.querySelectorAll('.token').forEach(t => {
      if (t.dataset.nodeType === nodeType) {
        t.style.backgroundColor = '#ffe8b3';
      }
    });
    
    // 現在のトークンはより濃い色
    this.style.backgroundColor = '#ffcc66';
  });
  
  token.addEventListener('mouseleave', function() {
    // すべてのハイライトを除去
    document.querySelectorAll('.token').forEach(t => {
      t.style.backgroundColor = '';
    });
  });
});
</script>
</body>
</html>"""

    # 出力
    output_file = Path(file_path).stem + "_highlighted.html"
    with open(output_file, "w") as f:
        f.write(html)

    print(f"\n✅ {output_file} を生成しました")


parse_to_html("test_syntax.jqe")
