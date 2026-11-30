// toeic-cards 纯逻辑单测 (node --test): 例句高亮 / 卡组重排 / 盒子标签。
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const {
  highlightExample, requeueCard, dropCard, boxTag, studyStats,
} = require("../../app/toeic/static/toeic-cards.js");

test("高亮: 原形命中", () => {
  const html = highlightExample("The manager didn't have any basis for firing.", "basis");
  assert.equal(
    html,
    "The manager didn&#39;t have any <b class=\"hl\">basis</b> for firing.");
});

test("高亮: 大小写不敏感", () => {
  const html = highlightExample("Please CONFIRM the order.", "confirm");
  assert.ok(html.includes("<b class=\"hl\">CONFIRM</b>"));
});

test("高亮: 词形变化走词干兜底 (occupied ← occupy)", () => {
  const html = highlightExample("Our company has occupied this office.", "occupy");
  assert.ok(html.includes("<b class=\"hl\">occupied</b>"));
});

test("高亮: 转义危险字符, 不注入", () => {
  const html = highlightExample('a <b> & "quote"', "quote");
  assert.equal(
    html,
    'a &lt;b&gt; &amp; &quot;<b class="hl">quote</b>&quot;');
});

test("高亮: 找不到就原文转义返回", () => {
  const html = highlightExample("Nothing here.", "basis");
  assert.equal(html, "Nothing here.");
});

test("重排: 不认识往后挪 2 张", () => {
  const cards = ["a", "b", "c", "d", "e"];
  assert.deepEqual(requeueCard(cards, 0), ["b", "c", "a", "d", "e"]);
  assert.deepEqual(cards, ["a", "b", "c", "d", "e"]);   // 原数组不动
});

test("重排: 队尾兜底", () => {
  assert.deepEqual(requeueCard(["a", "b", "c"], 1), ["a", "c", "b"]);
  assert.deepEqual(requeueCard(["a", "b"], 1), ["a", "b"]);   // 最后一张原地
});

test("出队: 认识直接删", () => {
  assert.deepEqual(dropCard(["a", "b", "c"], 1), ["a", "c"]);
  assert.deepEqual(dropCard(["a", "b", "c"], 2), ["a", "b"]);
});

test("盒子标签", () => {
  assert.equal(boxTag(0), "生词");
  assert.equal(boxTag(3), "盒 3");
  assert.equal(boxTag(6), "已掌握");
});

test("会话统计: 剩几张 + 新词几张", () => {
  const deck = [
    { box: 0, reps: 0 }, { box: 2, reps: 4 }, { box: 0, reps: 1 },
  ];
  assert.deepEqual(studyStats(deck), { left: 3, fresh: 1 });
});
