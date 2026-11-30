/* toeic-state — 全局状态与 API 壳 (经典脚本, boot 前先加载)。
   会话/进度都在服务端, 前端不落 localStorage; 401 统一回登录页。 */
/* exported $, esc, api, state, setView, showTop, toast */
"use strict";

function $(sel) {
  return document.querySelector(sel);
}

function esc(text) {
  return String(text ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[ch]);
}

// fetch 壳: JSON 进 JSON 出; 401 (会话过期) 回登录页, 其余错误抛出由调用方兜
async function api(path, opts = {}) {
  const init = { headers: {} };
  if (opts.method) { init.method = opts.method; }
  if (opts.body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(opts.body);
  }
  const resp = await fetch(path, init);
  if (resp.status === 401) {
    location.replace("/login");
    throw new Error("未登录");
  }
  if (!resp.ok) {
    let detail = `请求失败 (${resp.status})`;
    try {
      const data = await resp.json();
      if (data && data.detail) { detail = data.detail; }
    } catch (err) { /* 非 JSON 错误体, 用默认文案 */ }
    throw new Error(detail);
  }
  return resp.json();
}

// 页面状态 (服务端是唯一真相, 这里只存当前回合的工作副本)
const state = {
  view: "study",          // study / topics / topic-detail / me
  summary: null,          // /api/summary
  session: null,          // /api/session 原始队
  deck: [],               // 工作副本 (判不认识会重排)
  idx: 0,                 // 当前卡下标
  flipped: false,         // 当前卡翻面与否 (判分钮翻面前不露)
  topics: null,           // /api/topics
  words: null,            // 话题详情词表
  topicId: null,
  settings: 10,
  totalDone: 0,           // 本回合已判分数 (进度行 n/N 的 n)
};

// 视图切换 (tab + 顶栏形态联动)
function setView(name) {
  state.view = name;
  for (const v of ["study", "topics", "topic-detail", "me"]) {
    const el = $(`#view-${v}`);
    if (el) { el.hidden = v !== name; }
  }
  showTop(name);
  for (const tab of document.querySelectorAll(".tab")) {
    tab.classList.toggle("on", tab.dataset.view === name);
  }
}

// 顶栏: 学习视图露进度行, 其余露标题
function showTop(name) {
  const isStudy = name === "study";
  $("#top-study").hidden = !isStudy;
  $("#top-title").hidden = isStudy;
}

// 极简提示 (全页共用, 2.4s 自隐)
let toastTimer = 0;
function toast(text) {
  let el = $("#toast");
  if (!el) {
    el = document.createElement("div");
    el.id = "toast";
    document.body.appendChild(el);
  }
  el.textContent = text;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 2400);
}
