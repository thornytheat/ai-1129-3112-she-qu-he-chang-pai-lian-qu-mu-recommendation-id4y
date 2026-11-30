function visualization(rows) {
  if (!rows.length) return '<p class="empty">没有可对照的谱面音域。</p>';
  return `<div class="staff-scale"><span>C3</span><span>C4</span><span>C5</span><span>G5</span></div>${rows.map(row=>{const e=row.evidence;const start=Math.max(0,(e.floor_note-48)/36*100);const end=Math.min(100,(e.ceiling_note-48)/36*100);return `<button type="button" class="staff" data-id="${text(row.id)}"><strong>${text(row.title)}</strong><i style="--first:${start}%;--last:${end}%"></i><small>${e.floor_note}–${e.ceiling_note}</small></button>`;}).join('')}`;
}
function evidenceFor(row) {
  const e=row.evidence;
  return evidenceCard(row,[['声部',e.part_names],['音域',`${e.floor_note}–${e.ceiling_note} MIDI`],['排练',`${e.rehearsal_minutes} 分钟`],['余量',`${e.range_margin} 半音`],['语言',e.language],['曲风',e.style_matches]]);
}
