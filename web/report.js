"use strict";

const $ = (id) => document.getElementById(id);
const storageKey = "release-daily-v1";
const metricGroups = [
  {
    title: "常用指标", items: {
      market: {label: "大盘场次", unit: "场", market: true},
      shows: {label: "影片场次", unit: "场"},
      schedule: {label: "排片占比", unit: "%"},
      box: {label: "票房占比", unit: "%", presale: "预售票房占比"},
      gold: {label: "黄金场次", unit: "场"},
      goldShare: {label: "黄金场占比", reportLabel: "黄金场次占比", unit: "%"},
    },
  },
  {
    title: "影片票房与上座", items: {
      boxAmount: {label: "综合票房", unit: "元", presale: "综合预售票房"},
      splitBoxAmount: {label: "分账票房", unit: "元", presale: "分账预售票房"},
      splitBoxShare: {label: "分账票房占比", unit: "%", presale: "分账预售票房占比"},
      totalBoxAmount: {label: "累计综合票房", unit: "元"},
      totalSplitBoxAmount: {label: "累计分账票房", unit: "元"},
      boxRank: {label: "综合票房排名", unit: "名", presale: "综合预售票房排名"},
      admissionsPerShow: {label: "场均人次", unit: "人"},
      occupancy: {label: "上座率", unit: "%"},
      releaseInfo: {label: "上映信息"},
    },
  },
  {
    title: "大盘与排片明细", help: "黄金场排片占比和黄金场座位占比，分别以全国黄金时段总场次和总座位数为分母。", items: {
      marketBox: {label: "大盘综合票房", unit: "元", market: true, presale: "大盘综合预售票房"},
      marketSplitBox: {label: "大盘分账票房", unit: "元", market: true, presale: "大盘分账预售票房"},
      marketTickets: {label: "大盘总出票", unit: "张", market: true, presale: "大盘预售出票"},
      marketGold: {label: "大盘黄金场次", unit: "场", market: true},
      goldSchedule: {label: "黄金场排片占比", unit: "%"},
      marketSeats: {label: "大盘座位数", unit: "座", market: true},
      seats: {label: "影片座位数", unit: "座"},
      seatShare: {label: "座位占比", unit: "%"},
      marketGoldSeats: {label: "大盘黄金场座位数", unit: "座", market: true},
      goldSeats: {label: "影片黄金场座位数", unit: "座"},
      goldSeatShare: {label: "黄金场座位占比", unit: "%"},
    },
  },
  {
    title: "项目指标（手填）", items: {
      imaxShows: {label: "IMAX场次", unit: "场", manual: true},
      imaxShare: {label: "IMAX场次占比", unit: "%", manual: true},
      extra: {label: "其他项目指标", manual: true},
    },
  },
];
const metricDefinitions = Object.assign({}, ...metricGroups.map((group) => group.items));
const defaultMetrics = Object.keys(metricGroups[0].items);
const actionExamples = {
  pre: [
    "实时监测票补数据，动态调整票补策略",
    "同步实时数据，push影城首周场次",
    "排片&预售票房&竞品动态数据实时监测",
    "首周末排片持续沟通",
    "上线首周排片红包平台活动",
    "跟进阵地物料发运情况，跟进物料返图情况",
    "规划次周活动场相关事宜",
    "跟进反盗版相关工作",
    "各轮次宣传物料同步全国影城及影院群",
    "持续同步实时数据，push影城首周开场",
    "持续跟进维护平台线上活动",
    "持续监测票房数据，动态调整票补策略",
    "持续沟通首周末排片",
    "督促合作影城履约",
    "征集次周活动场影城名单",
    "各轮次宣传物料同步全国影城及影院群",
    "首周天降红包活动持续上线",
    "持续跟进平台活动在线情况",
    "持续跟活动影城周边发运情况",
    "持续跟进反盗版相关工作",
  ],
  post: [
    "实时监测票补数据，结合票房动态调整策略",
    "排片&预售票房&竞品动态数据实时监测",
    "实时同步次周末数据，优先推进特殊场与优质场次",
    "监测次周天降红包活动情况",
    "持续沟通次周末影城排片合作",
    "跟进活动影城公众号宣传发布情况",
    "持续监测场次质量，问题影城沟通排片调整",
    "跟进路演物料发运情况",
    "持续同步工作日优势影城，定向沟通工作日增场",
    "规划下周特殊场场次时间",
    "各轮宣传物料同步至全国影城及影院群",
    "维护次周活动场icon线上情况",
    "跟进次周工作日排片红包活动情况",
    "持续开展影片反盗版排查相关工作",
    "实时同步预售&排片数据，持续推动影城增加工作日场次",
    "持续跟进平台线上活动情况",
    "监测票房走势，动态调整票补策略",
    "持续沟通次周末影城排片合作",
    "跟进异业上画情况",
    "跟进活动影城公众号发布情况",
    "持续跟进影片盗版相关工作",
    "各轮次宣传物料持续同步全国影城及影院群",
  ],
};
const exampleActions = new Set([...actionExamples.pre, ...actionExamples.post]);
const workDays = ["今日", "明日"];
const detailLabels = {
  special: "特殊场开场情况",
  evening: "黄金场&晚间场开场情况",
};
const detailLinePattern = /^((?:[01]?\d|2[0-3]):[0-5]\d)(?:\s*[-–—−]\s*((?:[01]?\d|2[0-3]):[0-5]\d|24:00))?\s+(?:已开\s*)?((?:\d{1,3}(?:,\d{3})+|\d+)|\d+(?:\.\d+)?万)\s*场?$/;
const sectionNumbers = ["一", "二", "三", "四", "五"];
const today = () => new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Asia/Shanghai", year: "numeric", month: "2-digit", day: "2-digit",
}).format(new Date());
const dayShift = (day, amount) =>
  new Date(Date.parse(day + "T00:00:00Z") + amount * 86400000).toISOString().slice(0, 10);
const dayGap = (later, earlier) =>
  (Date.parse(later + "T00:00:00Z") - Date.parse(earlier + "T00:00:00Z")) / 86400000;
const dateLabel = (value) => value ? Number(value.slice(5, 7)) + "月" + Number(value.slice(8, 10)) + "日" : "日期待填";
const lines = (value) => value.split(/\r?\n/).map((item) => item.trim()).filter(Boolean);
const workLines = (value) => lines(value).map((item) => item.replace(/^\d+[.、)）]\s*/, "")).filter(Boolean);

function createRow(date, kind = "regular") {
  return {date, kind, extra: "", metrics: {}, auto: {}, status: "", stamp: ""};
}

function createDraft(mode) {
  const date = today();
  return {
    film: "", movieId: null, date, cutoff: "22:00", release: "", presale: "",
    rows: [createRow(mode === "pre" ? dayShift(date, 1) : date),
      createRow(dayShift(date, mode === "pre" ? 2 : 1))],
    selectedMetrics: [...defaultMetrics],
    detailMode: "none", details: {special: [], evening: []},
    actions: [[], []],
  };
}

function loadDrafts() {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    if (saved?.pre?.rows && saved?.post?.rows) {
      const customActions = new Set(saved.customActions ?? []);
      for (const mode of ["pre", "post"]) {
        const draft = saved[mode];
        if (!Array.isArray(draft.selectedMetrics)) {
          draft.selectedMetrics = [...defaultMetrics];
          if (draft.rows.some((row) => row.extra)) draft.selectedMetrics.push("extra");
        }
        if (!Array.isArray(draft.actions)) {
          draft.actions = workDays.map((_, index) => {
            const {fixed = "", daily = ""} = draft.work?.[index] ?? {};
            return [...workLines(fixed), ...workLines(daily)];
          });
          for (const action of draft.actions.flat()) {
            if (!exampleActions.has(action)) customActions.add(action);
          }
          delete draft.work;
        }
      }
      saved.customActions = [...customActions];
      return saved;
    }
  } catch {}
  return {mode: "post", pre: createDraft("pre"), post: createDraft("post"), customActions: []};
}

let state = loadDrafts();
let current = state[state.mode];
let actionStatus = "";
let output = {blocks: [], missing: 0};
let rowViews = new Map();
const activeRequests = new WeakMap();
let ocrResult = null;
let ocrEntries = {};
let ocrRequest = 0;
let ocrImageUrl = "";

function element(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text !== undefined) item.textContent = text;
  return item;
}

function button(text, className, onClick) {
  const item = element("button", className, text);
  item.type = "button";
  item.addEventListener("click", onClick);
  return item;
}

function input(type, value, label) {
  const item = element("input");
  item.type = type;
  item.value = value ?? "";
  if (label) item.setAttribute("aria-label", label);
  return item;
}

function wrap(label, control) {
  const item = element("label", "", label);
  item.append(control);
  return item;
}

function showCount(value) {
  return String(value ?? "").trim().replace(/\s*场$/, "");
}

function numericCount(value) {
  const clean = showCount(value).replaceAll(",", "");
  if (!/^[0-9]+(?:\.[0-9]+)?万?$/.test(clean)) return null;
  return clean.endsWith("万") ? Number(clean.slice(0, -1)) * 10000 : Number(clean);
}

function marketCount(value) {
  const clean = showCount(value);
  const amount = numericCount(clean);
  if (amount >= 10000 && !clean.endsWith("万")) return (amount / 10000).toFixed(1) + "万";
  return clean;
}

function withPercent(value) {
  const clean = String(value ?? "").trim().replace(/％$/, "%");
  return /^[0-9]+(\.[0-9]+)?$/.test(clean) ? clean + "%" : clean;
}

function goldenShare(row) {
  const gold = numericCount(row.metrics.gold);
  const shows = numericCount(row.metrics.shows);
  return gold !== null && shows > 0 && gold <= shows ? (gold * 100 / shows).toFixed(1) + "%" : "";
}

function selectedMetrics(draft, row) {
  return Object.keys(metricDefinitions).filter((key) =>
    draft.selectedMetrics.includes(key) && !(key === "market" && row.kind === "preview"));
}

function metricValue(row, key) {
  return key === "goldShare" ? (row.metrics[key] || goldenShare(row)) : (row.metrics[key] ?? "");
}

function formatMetric(value, unit) {
  const text = String(value).trim();
  if (!text || !unit) return text;
  if (unit === "%") return withPercent(text);
  if (unit === "名" && /^\d+$/.test(text)) return `第${text}名`;
  return text.endsWith(unit) ? text : text + unit;
}

function stage(draft, mode) {
  const release = draft.release ? dayGap(draft.date, draft.release) : null;
  const presale = draft.presale ? dayGap(draft.date, draft.presale) : null;
  if (mode === "post") return release >= 0 && release !== null ? `上映第${release + 1}天` : "上映进度";
  const prediction = release < 0 ? `映前${-release}天` : "映前";
  return presale !== null && presale >= 0 ? `官宣预售第${presale + 1}天（${prediction}）` : prediction;
}

function cutoffLabel(time) {
  if (!time) return "";
  const [hour, minute] = time.split(":");
  return minute === "00" ? `截止${Number(hour)}点` : `截止${time}`;
}

function makeReport(draft, mode) {
  const name = draft.film.trim();
  if (!name) return {blocks: [], missing: 0};
  const blocks = [];
  const add = (kind, text) => blocks.push({kind, text});
  let section = 0;
  let missing = 0;
  const heading = (text) => add("section", sectionNumbers[section++] + "、" + text);
  const metricText = (row) => {
    const preview = row.kind === "preview" && mode === "pre";
    const presale = row.presale ?? (row.date > draft.date && !preview);
    const items = [];
    for (const key of selectedMetrics(draft, row)) {
      const metric = metricDefinitions[key];
      const value = metricValue(row, key);
      if (key === "market" || key === "shows") {
        const count = key === "market" ? marketCount(value) : showCount(value);
        if (!count) missing += 1;
        const subject = key === "market" ? "大盘累计开场"
          : preview ? "共累计开场" : `《${name}》${mode === "pre" ? "累计预售" : ""}开场`;
        items.push(`${subject}${count || "【待填】"}场`);
      } else if (key === "extra") {
        items.push(...lines(row.extra));
      } else {
        const formatted = formatMetric(value, metric.unit);
        if (!formatted) continue;
        const label = (presale && metric.presale) || metric.reportLabel || metric.label;
        items.push(key === "releaseInfo" && formatted.startsWith("上映") ? formatted : label + formatted);
      }
    }
    return items.join("，");
  };

  add("title", `《${name}》${dateLabel(draft.date)}发行日报`);
  heading("【" + stage(draft, mode) + "】" + cutoffLabel(draft.cutoff));
  let subsection = 0;
  const subheading = (text) => add("subheading", `${++subsection}）${text}`);
  const sorted = [...draft.rows].sort((a, b) => a.date.localeCompare(b.date))
    .map((row) => ({date: row.date, kind: row.kind, text: metricText(row)}))
    .filter((row) => row.text);
  const details = draft.details[draft.detailMode]?.filter((row) => lines(row.text).length) ?? [];
  if (mode === "pre") {
    const presales = sorted.filter((row) => row.kind !== "preview");
    if (presales.length) subheading("今日开场情况");
    presales.forEach((row) => add("text", dateLabel(row.date) + row.text));
  } else {
    for (const row of sorted.filter((item) => item.date <= draft.date)) {
      const prefix = row.date === draft.date ? "今日" : dateLabel(row.date);
      subheading(prefix + "开场情况");
      add("text", prefix + row.text);
    }
  }
  if (details.length) {
    subheading(detailLabels[draft.detailMode]);
    for (const row of [...details].sort((a, b) => a.date.localeCompare(b.date))) {
      const type = draft.detailMode === "special" ? row.specialName?.trim() || "特殊场" : "黄金场&晚间场";
      add("text", `${dateLabel(row.date)}「${type}」`);
      for (const line of lines(row.text)) {
        const count = /^(.+?)\s+([\d,]+(?:\.\d+)?万?)\s*场?$/.exec(line);
        add("text", count ? `${count[1]} 已开${count[2]}场` : line);
      }
    }
  }
  if (mode === "post") {
    for (const row of sorted.filter((item) => item.date > draft.date)) {
      const prefix = dayGap(row.date, draft.date) === 1 ? "明日" : dateLabel(row.date);
      subheading(prefix + "开场进度");
      add("text", prefix + row.text);
    }
  } else {
    const previews = sorted.filter((row) => row.kind === "preview");
    if (previews.length) {
      heading("点映开场情况");
      previews.forEach((row) => add("text", dateLabel(row.date) + row.text));
    }
  }
  const workHeadings = mode === "pre" ? ["发行动作", "明日发行工作"] : ["发行工作", "明日重点发行工作"];
  draft.actions.forEach((entries, index) => {
    if (!entries.length) return;
    heading("【" + workHeadings[index] + "】");
    entries.forEach((entry, position) => add("text", `${position + 1}.${entry}`));
  });
  return {blocks, missing};
}

function update() {
  try {
    localStorage.setItem(storageKey, JSON.stringify(state));
    $("draft-state").textContent = "草稿保存在当前浏览器";
  } catch {
    $("draft-state").textContent = "当前浏览器无法保存草稿";
  }
  output = makeReport(current, state.mode);
  const report = $("report");
  const tags = {title: "h3", section: "h4", subheading: "h5", text: "p"};
  report.replaceChildren(...output.blocks.map((block) => element(tags[block.kind], "", block.text)));
  if (!output.blocks.length) report.append(element("p", "empty", "填写片名后显示日报正文"));
  $("copy").disabled = !output.blocks.length;
  $("export").disabled = !output.blocks.length;
  $("preview-status").textContent = actionStatus
    || (output.missing ? `还有 ${output.missing} 项场次待填，已在正文标记。` : "");
}

function bindBasics() {
  const mapping = {"report-date": "date", cutoff: "cutoff", release: "release", presale: "presale"};
  for (const [id, key] of Object.entries(mapping)) {
    $(id).addEventListener("change", (event) => {
      const value = event.target.value;
      if (key === "date" && !value) {
        event.target.value = current.date;
        return;
      }
      const previous = current[key];
      current[key] = value;
      actionStatus = "";
      if (key === "date" && state.mode === "post") {
        for (const row of current.rows) {
          const delta = dayGap(row.date, previous);
          if ((delta === 0 || delta === 1) && !Object.values(row.metrics).some(Boolean) && !row.extra) {
            resetRow(row, dayShift(value, delta));
          }
        }
        renderRows();
      }
      if (key === "release" && state.mode === "pre" && value) {
        const defaults = [dayShift(current.date, 1), dayShift(current.date, 2)];
        current.rows.slice(0, 2).forEach((row, index) => {
          if (row.date === defaults[index] && !Object.values(row.metrics).some(Boolean) && !row.extra) {
            resetRow(row, dayShift(value, index));
          }
        });
        renderRows();
      }
      update();
    });
  }
  $("film").addEventListener("input", (event) => changeFilm(event.target.value));
}

function changeFilm(name, movieId = null) {
  if (name.trim() !== current.film.trim() || (movieId && movieId !== current.movieId)) {
    for (const row of current.rows) {
      for (const key of Object.keys(row.auto)) delete row.metrics[key];
      row.auto = {};
      row.status = "";
      row.stamp = "";
      row.choices = [];
      delete row.presale;
      activeRequests.delete(row);
    }
    current.movieId = movieId;
    current.specialName = "";
    renderRows();
  }
  current.film = name;
  actionStatus = "";
  update();
}

function renderDraft() {
  $("film").value = current.film;
  $("report-date").value = current.date;
  for (const id of ["cutoff", "release", "presale"]) $(id).value = current[id];
  $("presale-field").hidden = state.mode === "post";
  for (const mode of ["pre", "post"]) $(mode).setAttribute("aria-pressed", String(state.mode === mode));
  $("template-label").textContent = state.mode === "pre" ? "映前模板" : "映后模板";
  $("detail-mode").value = current.detailMode;
  $("ocr-import-feedback").textContent = "";
  renderRows();
  renderMetricOptions();
  renderDetail();
  renderWorkCandidates();
  renderWorkOrder();
  update();
}

function resetRow(row, day) {
  row.date = day;
  row.metrics = {};
  row.auto = {};
  row.status = "";
  row.stamp = "";
  row.choices = [];
  delete row.presale;
  activeRequests.delete(row);
}

function rowLabel(row) {
  if (state.mode === "pre") return row.kind === "preview" ? "点映" : "预售";
  if (row.date === current.date) return "今日";
  if (dayGap(row.date, current.date) === 1) return "明日";
  return "放映日期";
}

function syncRow(row) {
  const view = rowViews.get(row);
  if (!view) return;
  for (const [key, control] of Object.entries(view.controls)) {
    if (document.activeElement !== control) control.value = row.metrics[key] ?? "";
  }
  if (view.controls.goldShare) view.controls.goldShare.placeholder = goldenShare(row) || "随场次计算";
  const busy = activeRequests.has(row);
  const unavailable = row.stamp && selectedMetrics(current, row).filter((key) =>
    !metricDefinitions[key].manual && !String(metricValue(row, key)).trim());
  const pending = unavailable?.length
    ? "待补 " + unavailable.map((key) => metricDefinitions[key].label).join("、")
    : "";
  const more = row.stamp && Object.keys(row.auto).some((key) => !current.selectedMetrics.includes(key))
    ? "其他已获取指标可在下方勾选" : "";
  view.status.textContent = busy ? "正在读取猫眼…"
    : [row.status, more, pending].filter(Boolean).join("。");
  view.fetch.disabled = busy;
  view.choices.hidden = busy || !row.choices?.length;
  $("fetch-all").disabled = current.rows.some((item) => activeRequests.has(item));
}

function renderRows() {
  rowViews = new Map();
  const cards = current.rows.map((row) => {
    const card = element("div", "metric-row");
    const top = element("div", "row-top");
    const dateInput = input("date", row.date, "放映日期");
    dateInput.addEventListener("change", () => {
      if (dateInput.value && dateInput.value !== row.date) {
        resetRow(row, dateInput.value);
        renderRows();
        actionStatus = "";
        update();
      } else {
        dateInput.value = row.date;
      }
    });
    top.append(element("h3", "", rowLabel(row)), dateInput);
    if (state.mode === "pre") {
      const kind = element("select");
      kind.setAttribute("aria-label", "映前数据类型");
      for (const [value, name] of Object.entries({regular: "预售", preview: "点映"})) {
        const option = element("option", "", name);
        option.value = value;
        kind.append(option);
      }
      kind.value = row.kind;
      kind.addEventListener("change", () => {
        row.kind = kind.value;
        renderRows();
        update();
      });
      top.append(kind);
    }
    const fetchButton = button("取数", "button secondary small", () => fetchRow(current, row));
    top.append(fetchButton);
    if (current.rows.length > 1) {
      const remove = button("移除", "delete", () => {
        current.rows = current.rows.filter((item) => item !== row);
        renderRows();
        update();
      });
      remove.setAttribute("aria-label", `移除${dateLabel(row.date)}开场数据`);
      top.append(remove);
    }
    const fields = element("div", "fields");
    const controls = {};
    const selected = selectedMetrics(current, row);
    for (const key of selected.filter((item) => item !== "extra")) {
      const {label, unit} = metricDefinitions[key];
      const control = input("text", row.metrics[key]);
      if (unit) control.inputMode = "decimal";
      control.maxLength = 30;
      control.placeholder = "待填";
      controls[key] = control;
      control.addEventListener("input", () => {
        row.metrics[key] = control.value;
        delete row.auto[key];
        if ((key === "shows" || key === "gold") && row.auto.goldShare) {
          delete row.metrics.goldShare;
          delete row.auto.goldShare;
        }
        if (row.stamp) row.status = `猫眼取数于 ${row.stamp}，已手工修改部分数据`;
        syncRow(row);
        actionStatus = "";
        update();
      });
      fields.append(wrap(label, control));
    }
    card.append(top, fields);
    if (!selected.length) card.append(element("p", "metric-empty", "从下方勾选本次要填写的指标。"));
    if (selected.includes("extra")) {
      const custom = element("textarea");
      custom.rows = 2;
      custom.maxLength = 3500;
      custom.value = row.extra;
      custom.placeholder = "每行一项，按项目填写";
      custom.addEventListener("input", () => {
        row.extra = custom.value;
        update();
      });
      const extras = wrap("其他项目指标", custom);
      extras.className = "row-extra";
      card.append(extras);
    }
    const status = element("p", "row-status");
    status.setAttribute("role", "status");
    const choices = button("选同名影片", "button secondary small", () => {
      $("picker-date").value = row.date;
      $("picker-state").textContent = "请选择影片编号。";
      showChoices(row.choices, row);
      $("movie-picker").showModal();
    });
    card.append(status, choices);
    rowViews.set(row, {controls, status, choices, fetch: fetchButton});
    syncRow(row);
    return card;
  });
  $("rows").replaceChildren(...cards);
}

function renderMetricOptions() {
  const groups = metricGroups.map((group, index) => {
    const details = element("details", "metric-group");
    details.open = index === 0 || Object.keys(group.items).some((key) => current.selectedMetrics.includes(key));
    details.append(element("summary", "", group.title));
    if (group.help) details.append(element("p", "help", group.help));
    const options = element("div", "metric-options");
    for (const [key, metric] of Object.entries(group.items)) {
      const option = input("checkbox", key);
      option.checked = current.selectedMetrics.includes(key);
      option.addEventListener("change", () => {
        if (option.checked) current.selectedMetrics.push(key);
        else current.selectedMetrics = current.selectedMetrics.filter((item) => item !== key);
        actionStatus = "";
        renderRows();
        update();
      });
      const label = element("label");
      label.append(option, element("span", "", metric.label));
      options.append(label);
    }
    details.append(options);
    return details;
  });
  $("metric-options").replaceChildren(...groups);
}

function renderDetail() {
  const kind = current.detailMode;
  $("detail-body").hidden = kind === "none";
  $("detail-rows").replaceChildren();
  if (kind === "none") return;
  for (const item of current.details[kind]) {
    const top = element("div", "row-top");
    const date = input("date", item.date, "分时明细日期");
    date.addEventListener("change", () => {
      if (date.value) item.date = date.value;
      else date.value = item.date;
      update();
    });
    top.append(date);
    if (kind === "special" && item.specialName) top.append(element("h3", "", item.specialName));
    top.append(button("移除", "delete", () => {
      current.details[kind] = current.details[kind].filter((row) => row !== item);
      renderDetail();
      update();
    }));
    const content = element("textarea");
    content.rows = 3;
    content.maxLength = 6000;
    content.placeholder = kind === "special" ? "例如 14:00 2368" : "例如 18:00–19:00 9642";
    content.value = item.text;
    content.addEventListener("input", () => {
      item.text = content.value;
      actionStatus = "";
      update();
    });
    const card = element("div", "metric-row");
    card.append(top, wrap("时段与场次", content));
    $("detail-rows").append(card);
  }
}

function parseDetailLine(line) {
  const match = detailLinePattern.exec(line.normalize("NFKC"));
  if (!match) return null;
  const [, start, end, count] = match;
  return {
    time: start.padStart(5, "0") + (end ? "–" + end.padStart(5, "0") : ""),
    count: count.replaceAll(",", ""),
    kind: end ? "evening" : "special",
  };
}

function resetOcrImage() {
  if (ocrImageUrl) URL.revokeObjectURL(ocrImageUrl);
  ocrImageUrl = "";
  $("ocr-original").hidden = true;
  $("ocr-original").removeAttribute("href");
}

function badgeKey(value) {
  return value.normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
}

function showBadgeReview(rows) {
  const panel = $("ocr-unmatched");
  panel.hidden = !rows.length;
  const chosen = new Set(lines($("ocr-entries").value).map((line) => parseDetailLine(line)?.time));
  const options = rows.map((row) => {
    const option = input("checkbox", row.time);
    option.checked = chosen.has(row.time);
    option.addEventListener("change", () => {
      const entries = lines($("ocr-entries").value).filter((line) => parseDetailLine(line)?.time !== row.time);
      if (option.checked) entries.push(row.time + " " + row.count);
      ocrEntries.special = entries.join("\n");
      $("ocr-entries").value = ocrEntries.special;
      $("apply-ocr").disabled = !entries.length;
    });
    const label = element("label");
    const observed = row.badges[0] || "徽标未读清";
    label.append(option, element("span", "", `${row.time} ${row.count}场 · ${observed}`));
    return label;
  });
  $("ocr-unmatched-rows").replaceChildren(...options);
}

function showOcrRows() {
  if (!ocrResult) return;
  const kind = $("ocr-kind").value;
  $("ocr-name-field").hidden = kind !== "special";
  const group = ocrResult.groups[kind === "special" ? "special" : "hourly"];
  const night = (time) => Number(time.slice(0, 2)) >= 18 || Number(time.slice(0, 2)) < 6;
  const matchKind = (time) => kind === "special" || night(time);
  const name = kind === "special" ? badgeKey($("ocr-name").value) : "";
  const matchBadge = (row) => !name || row.badges.some((tag) => badgeKey(tag).includes(name));
  const rows = group.rows.filter((row) => matchKind(row.time) && matchBadge(row));
  const unmatched = name ? group.rows.filter((row) => !matchBadge(row)) : [];
  const unread = group.unread.filter(matchKind);
  $("ocr-entries").value = ocrEntries[kind] ?? rows.map((row) => `${row.time} ${row.count}`).join("\n");
  const count = name ? `按徽标名称匹配到 ${rows.length} 条，可在下方核对其它行。`
    : rows.length ? `识别到 ${rows.length} 条，请核对时间和场次。`
    : "当前类型没有识别到完整的时段和场次。";
  const skipped = unread.length ? `未读清场次的时段 ${unread.join("、")}。` : "";
  const period = kind === "evening" ? "显示 18:00 至次日 06:00 前开始的小时段。" : "";
  $("ocr-row-note").textContent = [count, skipped, period].filter(Boolean).join(" ");
  showBadgeReview(unmatched);
  $("ocr-unmatched").open = Boolean(name && !rows.length);
  $("apply-ocr").disabled = !$("ocr-entries").value.trim();
}

async function recognizeScreenshot(file) {
  const run = ++ocrRequest;
  ocrResult = null;
  ocrEntries = {};
  resetOcrImage();
  $("ocr-review").hidden = true;
  $("ocr-date").value = "";
  if (file.size > 10 * 1024 * 1024) {
    $("ocr-status").textContent = "请选择一张不超过 10 MB 的截图。";
    return;
  }
  if (file.type === "image/jpeg" || file.type === "image/png") {
    ocrImageUrl = URL.createObjectURL(file);
    $("ocr-original").href = ocrImageUrl;
    $("ocr-original").hidden = false;
  }
  $("ocr-status").textContent = "正在本机识别截图…";
  try {
    const response = await fetch("/api/ocr", {
      method: "POST",
      headers: {"Content-Type": file.type || "application/octet-stream"},
      body: file,
    });
    const data = await response.json();
    if (run !== ocrRequest) return;
    if (!response.ok) throw new Error(data.error || "截图识别失败。");
    ocrResult = data;
    $("ocr-status").textContent = "识别完成";
    $("ocr-date").value = data.date ?? "";
    $("ocr-date-source").textContent = data.date
      ? `已从截图读到日期 ${data.date}，请核对。`
      : "截图中没有读到日期，请选择放映日期。";
    const kind = $("ocr-kind");
    if (current.detailMode === "none" && !data.groups.special.rows.length && data.groups.hourly.rows.length) {
      kind.value = "evening";
    }
    $("ocr-review").hidden = false;
    showOcrRows();
  } catch (error) {
    if (run === ocrRequest) $("ocr-status").textContent = error.message === "Failed to fetch"
      ? "连接已断开，请重新打开发行日报程序。"
      : error.message;
  }
}

function importOcrRows(event) {
  event.preventDefault();
  if (!ocrResult) return;
  const day = $("ocr-date").value;
  const kind = $("ocr-kind").value;
  const specialName = kind === "special" ? $("ocr-name").value.trim() : "";
  const source = lines($("ocr-entries").value);
  const imported = new Map();
  for (const line of source) {
    const parsed = parseDetailLine(line);
    if (parsed?.kind !== kind) {
      $("ocr-status").textContent = `请检查这一行的时间和场次格式 ${line}`;
      return;
    }
    if (imported.has(parsed.time)) {
      $("ocr-status").textContent = `时段 ${parsed.time} 重复，请保留要写入的一条。`;
      return;
    }
    imported.set(parsed.time, parsed.time + " " + parsed.count);
  }
  if (!day || !imported.size) return;
  const count = imported.size;
  const rows = current.details[kind];
  const existing = rows.find((item) => item.date === day && (item.specialName || "") === specialName);
  if (existing) {
    const saved = lines(existing.text).map((line) => {
      const match = parseDetailLine(line);
      if (match && imported.has(match.time)) {
        const replacement = imported.get(match.time);
        imported.delete(match.time);
        return replacement;
      }
      return line;
    });
    existing.text = [...saved, ...imported.values()].join("\n");
  } else {
    rows.push({date: day, text: [...imported.values()].join("\n"), specialName});
  }
  if (kind === "special") current.specialName = specialName;
  current.detailMode = kind;
  $("detail-mode").value = kind;
  $("ocr-import-feedback").textContent = `已写入 ${dateLabel(day)}的 ${count} 条分时场次。`;
  $("ocr-dialog").close();
  renderDetail();
  actionStatus = "";
  update();
}

function renderWorkCandidates() {
  const list = $("work-list");
  const query = $("work-filter").value.trim().toLowerCase();
  const otherMode = state.mode === "pre" ? "post" : "pre";
  const candidates = new Set([...state.customActions, ...actionExamples[state.mode], ...actionExamples[otherMode]]);
  const rows = [];
  for (const action of candidates) {
    if (!action.toLowerCase().includes(query)) continue;
    const row = element("tr");
    row.append(element("td", "", action));
    workDays.forEach((day, index) => {
      const cell = element("td");
      const option = input("checkbox", action, day + " " + action);
      option.checked = current.actions[index].includes(action);
      option.addEventListener("change", () => {
        if (option.checked) current.actions[index].push(action);
        else current.actions[index] = current.actions[index].filter((entry) => entry !== action);
        actionStatus = "";
        renderWorkOrder();
        update();
      });
      cell.append(option);
      row.append(cell);
    });
    rows.push(row);
  }
  if (!rows.length) {
    const empty = element("tr");
    const message = element("td", "", "没有找到对应的动作。");
    message.colSpan = 3;
    empty.append(message);
    rows.push(empty);
  }
  list.replaceChildren(...rows);
}

function renderWorkOrder(focus = null) {
  const counts = current.actions.map((items) => items.length);
  $("work-count").textContent = `今日已选 ${counts[0]} 项 · 明日已选 ${counts[1]} 项`;
  $("work-order").hidden = !counts.some(Boolean);
  let focusTarget;
  const groups = current.actions.map((items, dayIndex) => {
    const day = workDays[dayIndex];
    const group = element("section", "work-order-group");
    group.append(element("h4", "", day + "顺序"));
    if (!items.length) {
      group.append(element("p", "help", "尚未勾选动作。"));
      return group;
    }
    const list = element("ol");
    items.forEach((action, index) => {
      const item = element("li");
      const line = element("div", "work-order-item");
      const controls = element("div", "work-order-buttons");
      for (const [step, label] of [[-1, "上移"], [1, "下移"]]) {
        const destination = index + step;
        const move = button(label, "button secondary small", () => {
          [items[index], items[destination]] = [items[destination], items[index]];
          renderWorkOrder({dayIndex, index: destination, step});
          actionStatus = "";
          update();
        });
        move.setAttribute("aria-label", `${label}${day}第 ${index + 1} 条动作`);
        move.disabled = destination < 0 || destination >= items.length;
        if (focus?.dayIndex === dayIndex && focus.index === index && !move.disabled) {
          if (!focusTarget || focus.step === step) focusTarget = move;
        }
        controls.append(move);
      }
      if (!exampleActions.has(action) && !state.customActions.includes(action)) {
        const remove = button("移除", "button secondary small", () => {
          items.splice(index, 1);
          actionStatus = "";
          renderWorkOrder();
          update();
        });
        remove.setAttribute("aria-label", `移除${day}第 ${index + 1} 条动作`);
        controls.append(remove);
      }
      line.append(element("span", "", action), controls);
      item.append(line);
      list.append(item);
    });
    group.append(list);
    return group;
  });
  $("work-order-lists").replaceChildren(...groups);
  focusTarget?.focus();
}

async function request(path) {
  const response = await fetch(path);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "读取失败");
  return data;
}

async function fetchRow(draft, row) {
  if (activeRequests.has(row)) return;
  const film = draft.film.trim();
  if (!film) {
    actionStatus = "请先输入片名，或从猫眼选片。";
    update();
    $("film").focus();
    return;
  }
  const token = Symbol();
  const baseline = {...row.metrics};
  activeRequests.set(row, token);
  syncRow(row);
  const query = new URLSearchParams({date: row.date, name: film});
  if (draft.movieId) query.set("movieId", draft.movieId);
  try {
    const result = await request("/api/metrics?" + query);
    if (activeRequests.get(row) !== token || !draft.rows.includes(row)) return;
    if (result.movieId) draft.movieId = result.movieId;
    row.choices = result.movieId ? [] : result.choices;
    const selected = selectedMetrics(draft, row);
    let found = 0;
    for (const [key, value] of Object.entries(result.metrics)) {
      const metric = metricDefinitions[key];
      if (!metric || value === null || value === "" || (!metric.market && !result.movieId)) continue;
      if (row.metrics[key] !== baseline[key]) continue;
      if (baseline[key] && !row.auto[key]) continue;
      if (key === "goldShare" && (!row.auto.gold || !row.auto.shows)) continue;
      row.metrics[key] = String(value);
      row.auto[key] = true;
      if (selected.includes(key)) found++;
    }
    row.presale = result.presale;
    row.stamp = `${result.fetched.slice(5, 10)} ${result.fetched.slice(11, 16)}`;
    const info = found ? `已填入 ${found} 项 · 取数时间 ${row.stamp}` : `取数时间 ${row.stamp}`;
    row.status = [info, ...result.messages].join("。");
  } catch (error) {
    if (activeRequests.get(row) !== token) return;
    row.status = error.message === "Failed to fetch" ? "本地程序连接已断开，请重新打开 EXE" : error.message;
  } finally {
    if (activeRequests.get(row) === token) {
      activeRequests.delete(row);
      syncRow(row);
      update();
    }
  }
}

let pickerVersion = 0;

function showChoices(movies, retryRow) {
  const list = $("movie-list");
  list.replaceChildren();
  for (const movie of movies) {
    const option = button(movie.name, "", () => {
      $("film").value = movie.name;
      changeFilm(movie.name, movie.id);
      $("movie-picker").close();
      if (retryRow) fetchRow(current, retryRow);
    });
    option.append(element("small", "", "#" + movie.id));
    list.append(option);
  }
}

async function findMovies() {
  const version = ++pickerVersion;
  const date = $("picker-date").value;
  const status = $("picker-state");
  const list = $("movie-list");
  list.replaceChildren();
  if (!date) {
    status.textContent = "请选择放映日期。";
    return;
  }
  status.textContent = "正在读取猫眼排片榜…";
  try {
    const result = await request("/api/catalogue?" + new URLSearchParams({date}));
    if (version !== pickerVersion) return;
    status.textContent = "榜外影片也可直接填写完整片名。";
    showChoices(result.movies);
  } catch (error) {
    if (version === pickerVersion) status.textContent = error.message;
  }
}

for (const mode of ["pre", "post"]) {
  $(mode).addEventListener("click", () => {
    state.mode = mode;
    current = state[mode];
    actionStatus = "";
    renderDraft();
  });
}
bindBasics();
$("add-row").addEventListener("click", () => {
  const last = current.rows.map((row) => row.date).sort().at(-1) || current.date;
  current.rows.push(createRow(dayShift(last, 1)));
  renderRows();
  update();
  $("rows").lastElementChild.querySelector('input[type="date"]').focus();
});
$("detail-mode").addEventListener("change", (event) => {
  current.detailMode = event.target.value;
  $("ocr-import-feedback").textContent = "";
  const items = current.details[current.detailMode];
  if (items && !items.length) items.push({date: current.rows[0]?.date ?? current.date, text: ""});
  renderDetail();
  update();
});
$("open-ocr").addEventListener("click", () => {
  $("ocr-status").textContent = "";
  $("ocr-kind").value = current.detailMode === "evening" ? "evening" : "special";
  $("ocr-name").value = current.specialName || "";
  $("ocr-name-field").hidden = $("ocr-kind").value === "evening";
  $("ocr-file").value = "";
  $("ocr-review").hidden = true;
  $("ocr-dialog").showModal();
});
$("close-ocr").addEventListener("click", () => $("ocr-dialog").close());
$("ocr-dialog").addEventListener("close", () => {
  ocrRequest++;
  ocrResult = null;
  resetOcrImage();
});
$("choose-ocr-file").addEventListener("click", () => $("ocr-file").click());
$("ocr-file").addEventListener("change", (event) => {
  if (event.target.files.length) recognizeScreenshot(event.target.files[0]);
  event.target.value = "";
});
$("ocr-dialog").addEventListener("paste", (event) => {
  const image = [...event.clipboardData.items].find((item) =>
    item.kind === "file" && item.type.startsWith("image/"))?.getAsFile();
  if (!image) return;
  event.preventDefault();
  recognizeScreenshot(image);
});
$("ocr-drop").addEventListener("dragover", (event) => {
  if (!event.dataTransfer.types.includes("Files")) return;
  event.preventDefault();
  $("ocr-drop").classList.add("is-over");
});
$("ocr-drop").addEventListener("dragleave", (event) => {
  if (!$("ocr-drop").contains(event.relatedTarget)) $("ocr-drop").classList.remove("is-over");
});
$("ocr-drop").addEventListener("drop", (event) => {
  event.preventDefault();
  $("ocr-drop").classList.remove("is-over");
  if (event.dataTransfer.files.length) recognizeScreenshot(event.dataTransfer.files[0]);
});
$("ocr-kind").addEventListener("change", showOcrRows);
$("ocr-name").addEventListener("input", () => {
  delete ocrEntries.special;
  showOcrRows();
});
$("ocr-entries").addEventListener("input", (event) => {
  ocrEntries[$("ocr-kind").value] = event.target.value;
  $("apply-ocr").disabled = !event.target.value.trim();
  $("ocr-status").textContent = "核对后即可写入日报。";
});
$("ocr-review").addEventListener("submit", importOcrRows);
$("add-detail").addEventListener("click", () => {
  const items = current.details[current.detailMode];
  const last = items.at(-1)?.date || current.date;
  items.push({date: dayShift(last, 1), text: ""});
  renderDetail();
  update();
  $("detail-rows").lastElementChild.querySelector("textarea").focus();
});
$("work-filter").addEventListener("input", () => {
  $("work-feedback").textContent = "";
  renderWorkCandidates();
  $("work-candidates").scrollTop = 0;
});
$("work-add").addEventListener("submit", (event) => {
  event.preventDefault();
  const field = $("work-new");
  const entries = [...new Set(workLines(field.value))];
  const known = new Set([...exampleActions, ...state.customActions]);
  const added = entries.filter((entry) => !known.has(entry));
  if (!entries.length) {
    $("work-feedback").textContent = "请填写要加入的发行动作。";
    field.focus();
    return;
  }
  if (added.length) state.customActions.unshift(...added);
  field.value = "";
  $("work-filter").value = entries.length === 1 ? entries[0] : "";
  $("work-feedback").textContent = added.length ? `已加入 ${added.length} 项，可在下方勾选。` : "这些动作已在候选列表。";
  renderWorkCandidates();
  $("work-candidates").scrollTop = 0;
  update();
});
$("fetch-all").addEventListener("click", async () => {
  const draft = current;
  actionStatus = "";
  await Promise.all(draft.rows.map((row) => fetchRow(draft, row)));
});
$("pick-film").addEventListener("click", () => {
  $("picker-date").value = current.rows[0]?.date || current.date;
  $("movie-picker").showModal();
  findMovies();
});
$("picker-search").addEventListener("click", findMovies);
$("close-picker").addEventListener("click", () => $("movie-picker").close());
$("movie-picker").addEventListener("close", () => { pickerVersion++; });
$("copy").addEventListener("click", async () => {
  const text = output.blocks.map((block) =>
    (block.kind === "section" ? "\n" : "") + block.text).join("\n");
  try {
    await navigator.clipboard.writeText(text);
    actionStatus = "已复制日报正文。";
    update();
  } catch {
    actionStatus = "正文已选中，可按 Ctrl+C 复制。";
    update();
    const range = document.createRange();
    range.selectNodeContents($("report"));
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
  }
});
$("export").addEventListener("click", async () => {
  const title = output.blocks[0]?.text.replace(/[<>:"/\\|?*]/g, "_");
  if (!title) return;
  $("export").disabled = true;
  try {
    const response = await fetch("/api/word", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({title, blocks: output.blocks}),
    });
    if (!response.ok) throw new Error((await response.json()).error);
    const url = URL.createObjectURL(await response.blob());
    const link = element("a");
    link.href = url;
    link.download = title + ".docx";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
    actionStatus = "已请求下载 Word 文档。";
  } catch (error) {
    actionStatus = error.message;
  }
  update();
});
let presenceLifetime;

function trackReportPage() {
  if (presenceLifetime && !presenceLifetime.signal.aborted) return;
  presenceLifetime = new AbortController();
  const {signal} = presenceLifetime;
  const connect = () => new Promise((finished) => {
    if (signal.aborted) {
      finished();
      return;
    }
    const stream = new EventSource("/api/presence");
    signal.addEventListener("abort", () => {
      stream.close();
      finished();
    }, {once: true});
  });

  // One connection per browser profile leaves room for normal HTTP requests.
  if (navigator.locks) {
    navigator.locks.request("film-release-daily-presence", {signal}, connect).catch(() => {
      if (!signal.aborted) connect();
    });
  } else {
    connect();
  }
}

window.addEventListener("pagehide", () => presenceLifetime?.abort());
window.addEventListener("pageshow", trackReportPage);

$("quit").addEventListener("click", async () => {
  $("quit").disabled = true;
  try {
    const response = await fetch("/api/quit", {method: "POST"});
    if (!response.ok) throw new Error("程序未能确认退出");
    presenceLifetime?.abort();
    $("fetch-all").disabled = true;
    $("export").disabled = true;
    $("draft-state").textContent = "程序正在退出，可双击「发行日报」重新打开。";
  } catch {
    $("quit").disabled = false;
    $("draft-state").textContent = "无法确认程序是否已退出。";
  }
});

renderDraft();
trackReportPage();
