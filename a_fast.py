#!/usr/bin/env python3
import re
import subprocess
from collections import defaultdict
from pathlib import Path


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
    print("[INFO] パース結果から位置情報を抽出中...")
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

    # 位置情報をソート（小さい範囲を優先）
    highlights.sort(key=lambda h: (h["start"], h["end"], h["type"]))

    # position_map を最適化：各位置の最小ハイライトを事前計算
    print("[INFO] position_map を最適化中...")
    optimized_position_map = {}

    for pos, candidates in position_map.items():
        if len(candidates) == 1:
            optimized_position_map[pos] = candidates[0]
        else:
            # 最小範囲を選択
            min_size = float("inf")
            best = candidates[0]
            for h in candidates:
                size = (h["end"][0] - h["start"][0]) * 1000 + (
                    h["end"][1] - h["start"][1]
                )
                if size < min_size:
                    min_size = size
                    best = h
            optimized_position_map[pos] = best

    position_map = optimized_position_map
    print(f"[INFO] position_map 最適化完成: {len(position_map)} エントリ")

    # 子ノード情報を高速インデックス（逆向きサーチ）
    print("[INFO] 子ノード情報をキャッシング中...")
    parent_to_children = defaultdict(list)

    for i in range(len(highlights)):
        h = highlights[i]
        # この子が属する親を逆向きに探す（最初に見つかったのが最小親）
        for j in range(i - 1, -1, -1):
            candidate = highlights[j]
            if candidate["start"] < h["start"] and candidate["end"] >= h["end"]:
                parent_key = (candidate["start"], candidate["end"])
                parent_to_children[parent_key].append(h)
                break  # 最初に見つかった親で終了

    print(f"[INFO] キャッシング完成: {len(parent_to_children)} 親ノード")

    # 各行を処理
    print(f"[INFO] HTML生成中...")
    lines = code.split("\n")

    for line_no, line in enumerate(lines):
        if line_no % 200 == 0:
            print(f"  進捗: {line_no}/{len(lines)}")

        html += f'<span class="line-no">{line_no + 1:3d}</span>'

        col_no = 0
        while col_no < len(line):
            char = line[col_no]
            pos = (line_no, col_no)

            # position_map から直接最小ハイライトを取得（O(1)）
            active_highlight = position_map.get(pos)

            if active_highlight:
                start_line, start_col = active_highlight["start"]
                end_line, end_col = active_highlight["end"]
                node_type = active_highlight["type"]

                # ツールチップ情報を構築
                node_info = (
                    f"{node_type} [{start_line},{start_col}]-[{end_line},{end_col}]"
                )

                # 子ノード情報をキャッシュから取得（最初の4個）
                parent_key = (active_highlight["start"], active_highlight["end"])
                children = parent_to_children.get(parent_key, [])[:4]

                children_info = ""
                if children:
                    children_info = "<br/>➤ Children: " + ", ".join(
                        [c["type"] for c in children]
                    )
                    # 全子ノード数
                    total_children = len(parent_to_children.get(parent_key, []))
                    if len(children) < total_children:
                        children_info += f", +{total_children - len(children)} more"

                tooltip_text = node_info + children_info

                html += f'<span class="token {node_type}" data-node-type="{node_type}" data-range="[{start_line},{start_col}]-[{end_line},{end_col}]">'
                html += f'<span class="tooltip">{tooltip_text}</span>'

                # 単一行のハイライトのみ処理（複数行は無視）
                if end_line == line_no:
                    # 現在の行内で終了
                    for col in range(col_no, min(end_col, len(line))):
                        char = line[col]
                        html += {"<": "&lt;", ">": "&gt;", "&": "&amp;"}.get(char, char)
                    col_no = min(end_col, len(line))
                else:
                    # 複数行のハイライト：この行の終端まで処理
                    for col in range(col_no, len(line)):
                        char = line[col]
                        html += {"<": "&lt;", ">": "&gt;", "&": "&amp;"}.get(char, char)
                    col_no = len(line)

                html += "</span>"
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
