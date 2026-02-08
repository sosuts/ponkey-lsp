/**
 * @file Ponkey grammar for tree-sitter
 * @author sosuts
 * @license MIT
 */

/// <reference types="tree-sitter-cli/dsl" />
// @ts-check

const PREC = {
  PAREN_DECLARATOR: -10,
  ASSIGNMENT: -2,
  CONDITIONAL: -1,
  DEFAULT: 0,
  LOGICAL_OR: 1,
  LOGICAL_AND: 2,
  INCLUSIVE_OR: 3,
  EXCLUSIVE_OR: 4,
  BITWISE_AND: 5,
  EQUAL: 6,
  RELATIONAL: 7,
  OFFSETOF: 8,
  SHIFT: 9,
  ADD: 10,
  MULTIPLY: 11,
  CAST: 12,
  SIZEOF: 13,
  UNARY: 14,
  CALL: 15,
  FIELD: 16,
  SUBSCRIPT: 17,
};

module.exports = grammar({
  name: "ponkey",

  extras: ($) => [token(/\s/), $.comment],

  rules: {
    source_file: ($) => $.headers,
    comment: ($) => token(/%[^%]*%/),
    headers: ($) =>
      seq(
        seq($.const, $._include, $.filename),
        seq($.type, $._include, $.filename),
      ),
    const: ($) => token("const"),
    type: ($) => token("type"),
    _include: ($) => token("#include"),
    // Windowsのファイル名: 英数字、_、-, ., \, /, :, スペース、日本語（ひらがな・カタカナ・漢字）も許可
    filename: ($) =>
      token(
        seq(
          '"',
          /[A-Za-z0-9_\-\.\\\/ :\u3040-\u30FF\u4E00-\u9FFF\uFF10-\uFF19]+/,
          '"',
        ),
      ),
    assignment_expression: ($) =>
      prec.right(
        PREC.ASSIGNMENT,
        seq(
          field("left", $._assignment_left_expression),
          field(
            "operator",
            choice(
              "=",
              "*=",
              "/=",
              "%=",
              "+=",
              "-=",
              "<<=",
              ">>=",
              "&=",
              "^=",
              "|=",
            ),
          ),
          field("right", $.expression),
        ),
      ),
    call_expression: ($) =>
      prec(
        PREC.CALL,
        seq(
          field("function", $.expression),
          field("arguments", $.argument_list),
        ),
      ),
    argument_list: ($) =>
      seq("(", commaSep(choice($.expression, $.compound_statement)), ")"),
    _assignment_left_expression: ($) =>
      choice(
        $.identifier,
        $.call_expression,
        $.field_expression,
        $.subscript_expression,
        $.parenthesized_expression,
      ),
    identifier: (_) =>
      /(\p{XID_Start}|\$|_|\\u[0-9A-Fa-f]{4}|\\U[0-9A-Fa-f]{8})(\p{XID_Continue}|\$|\\u[0-9A-Fa-f]{4}|\\U[0-9A-Fa-f]{8})*/,
  },
});

/**
 * Creates a rule to match one or more of the rules separated by a comma
 *
 * @param {Rule} rule
 *
 * @returns {SeqRule}
 */
function commaSep1(rule) {
  return seq(rule, repeat(seq(",", rule)));
}
