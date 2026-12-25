// 深圳大学 × 人工智能学院温润矿物纸学术编辑部色板（供 ECharts / SVG / Canvas 统一调用）
export const SZU_PALETTE = Object.freeze({
  szuRed: '#7A0C35',
  szuRedHover: '#610829',
  szuCrimsonDeep: '#4D0620',
  szuRedBright: '#C85A7C',
  szuRedSoft: '#F6EFF2',

  aiBlue: '#182F53',
  aiBlueHover: '#112340',
  aiNavyBlock: '#182F53',
  aiNavyDeep: '#122138',
  aiBlueBright: '#5B82B8',
  aiBlueSoft: '#EEF2F7',

  aiCyan: '#1F6A58',
  aiCyanBright: '#6BB3A0',
  aiCyanSoft: '#EDF5F2',

  szuGold: '#8A6A2F',
  szuGoldMetal: '#B5945B',
  szuGoldBright: '#CFAF70',
  szuGoldSoft: '#F8F4EC',

  stageNavy: '#122138',
  stageNavy2: '#1A2E4C',
  stageInk: '#F4F6FA',
  stageMuted: '#9FB0C7',
  stageHairline: 'rgba(196, 210, 230, 0.16)',

  canvasBg: '#F5F4F0',
  surfaceBg: '#ECEAE4',
  mutedBg: '#E3E0D8',
  cardBg: '#FDFCFA',
  elevatedBg: '#FFFFFF',
  surfaceHover: '#F1EFEA',
  inkPrimary: '#141C26',
  inkSecondary: '#425063',
  inkMuted: '#526072',
  inkSubtle: '#5B687A',
  inkFaint: '#758396',
  inkOnBrand: '#FAFBFD',
  hairline: 'rgba(20, 28, 38, 0.13)',
  borderSubtle: 'rgba(20, 28, 38, 0.08)',
  borderStrong: 'rgba(20, 28, 38, 0.24)',
  gridLine: 'rgba(20, 28, 38, 0.09)',
  gridLineSubtle: 'rgba(20, 28, 38, 0.06)',
  axisLine: 'rgba(20, 28, 38, 0.18)',
  tooltipBg: 'rgba(255, 255, 255, 0.96)',
  tooltipBorder: 'rgba(20, 28, 38, 0.15)',
  tooltipText: '#141C26',
  tooltipDarkBg: 'rgba(18, 33, 56, 0.95)',
  tooltipDarkBorder: 'rgba(196, 210, 230, 0.22)',
  tooltipDarkText: '#F4F6FA',
  danger: '#8E1B3A',

  chartSeries: ['#182F53', '#7A0C35', '#1F6A58', '#8A6A2F', '#4F6D9A', '#5B687A'],
})

const TOOLTIP_HTML_ESCAPE_MAP = Object.freeze({
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;',
})

export function escapeTooltipHtml(str) {
  return String(str ?? '').replace(/[&<>"']/g, (ch) => TOOLTIP_HTML_ESCAPE_MAP[ch] || ch)
}

export const PAPER_TOOLTIP_BASE = Object.freeze({
  confine: true,
  backgroundColor: 'rgba(253, 252, 250, 0.96)',
  borderColor: 'rgba(13, 37, 76, 0.14)',
  borderWidth: 1,
  padding: [10, 14],
  extraCssText:
    'backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px); box-shadow: 0 10px 28px rgba(13, 37, 76, 0.12); border-radius: 6px; font-variant-numeric: tabular-nums;',
  textStyle: {
    color: '#102038',
    fontSize: 12,
    fontFamily: "'HarmonyOS Sans SC', 'PingFang SC', 'Microsoft YaHei UI', system-ui, sans-serif",
  },
})

export const DARK_STAGE_TOOLTIP_BASE = Object.freeze({
  confine: true,
  backgroundColor: 'rgba(12, 23, 42, 0.95)',
  borderColor: 'rgba(200, 162, 106, 0.34)',
  borderWidth: 1,
  padding: [10, 14],
  extraCssText:
    'backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px); box-shadow: 0 12px 30px rgba(7, 14, 28, 0.42), inset 0 1px 0 rgba(200, 162, 106, 0.16); border-radius: 6px; font-variant-numeric: tabular-nums;',
  textStyle: {
    color: '#F5F4F0',
    fontSize: 12,
    fontFamily: "'HarmonyOS Sans SC', 'PingFang SC', 'Microsoft YaHei UI', system-ui, sans-serif",
  },
})

export default SZU_PALETTE
