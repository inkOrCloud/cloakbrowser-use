# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""JavaScript snippets evaluated against DOM nodes for page interaction."""

from __future__ import annotations

_CHECK_STATE_JS = """function() {
  if (typeof this.checked === "boolean") {
    return {
      actionable: !this.disabled,
      checked: this.checked,
      tag: (this.tagName || "").toLowerCase(),
      type: (this.type || "").toLowerCase()
    };
  }
  const aria = this.getAttribute ? this.getAttribute("aria-checked") : null;
  if (aria === "true" || aria === "false") {
    return {
      actionable: this.getAttribute("aria-disabled") !== "true",
      checked: aria === "true",
      tag: (this.tagName || "").toLowerCase(),
      type: null
    };
  }
  return { actionable: false, checked: null, tag: (this.tagName || "").toLowerCase() };
}"""

_SELECT_OPTION_JS = """function(criteria) {
  if ((this.tagName || "").toUpperCase() !== "SELECT") {
    return { ok: false, reason: "Target element is not a <select> element." };
  }
  if (this.disabled) {
    return { ok: false, reason: "Target <select> element is disabled." };
  }
  const wantValues = new Set(criteria.values || []);
  const wantLabels = new Set(criteria.labels || []);
  const wantIndexes = new Set(criteria.indexes || []);
  const opts = Array.from(this.options || []);
  const matched = [];
  for (let i = 0; i < opts.length; i += 1) {
    const opt = opts[i];
    const hit = wantValues.has(opt.value) || wantLabels.has(opt.text) || wantIndexes.has(i);
    if (hit) {
      matched.push(opt);
    }
  }
  if (matched.length === 0) {
    return { ok: false, reason: "No matching <option> found in <select>." };
  }
  if (this.multiple) {
    for (const opt of opts) {
      opt.selected = matched.includes(opt);
    }
  } else {
    const chosen = matched[0];
    chosen.selected = true;
    this.value = chosen.value;
  }
  this.dispatchEvent(new Event("input", { bubbles: true }));
  this.dispatchEvent(new Event("change", { bubbles: true }));
  const selected = Array.from(this.selectedOptions || []).map((opt) => opt.value);
  return { ok: true, selected };
}"""
