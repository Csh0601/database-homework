export const SZU_BRAND = Object.freeze({
  university: '深圳大学',
  universityEn: 'SHENZHEN UNIVERSITY',
  school: '人工智能学院',
  schoolFull: '深圳大学人工智能学院',
  schoolEn: 'School of Artificial Intelligence',
  lab: '大数据系统计算技术国家工程实验室',
  labShort: '大数据国家工程实验室',
  labEn: 'National Engineering Lab for Big Data System Computing Technology',
  jointTitle: '深圳大学 · 人工智能学院 × 大数据系统计算技术国家工程实验室',
  jointShort: '深圳大学 · 人工智能学院 × 大数据国家工程实验室',
  jointCompact: '深大 AI 学院 × 大数据国家工程实验室',
  classCode: 'IEEE202401',
  classDisplay: '人工智能（IEEE荣誉班）',
  platformTitle: '人工智能（IEEE荣誉班）· 班级事务与活动管理平台',
  majorDisplay: '人工智能（大数据与智能系统荣誉方向）',
  campusLocationDefault: '深圳大学沧海校区致真楼 10 楼研讨室',
})

export const LOGO_PATHS = Object.freeze({
  szuLogo: '/branding/szu-logo.svg',
  szuLogoWhite: '/branding/szu-logo-white.svg',
  szuLogoCrimson: '/branding/szu-logo-crimson.svg',
  szuEmblem: '/branding/szu-emblem.svg',
  szuEmblemWhite: '/branding/szu-emblem-white.svg',
  szuEmblemPng: '/branding/szu-emblem.png',
  szuEmblemWhitePng: '/branding/szu-emblem-white.png',
  aiEmblem: '/branding/szu-ai-logo-cutout.png',
  aiEmblemOnDark: '/branding/szu-ai-logo-on-red.png',
  aiHorizontalWhite: '/branding/szu-ai-logo-horizontal-white.png',
  bdscEmblem: '/branding/szu-bdsc-logo-cutout.png',
  bdscEmblemOnDark: '/branding/szu-bdsc-logo-on-red.png',
  bdscHorizontalWhite: '/branding/szu-bdsc-logo-horizontal-white.png',
})

export function formatJointDepartment(raw) {
  const s = String(raw || '').trim()
  if (!s || s.includes('计算机与电子') || (!s.includes('深圳大学') && !s.includes('人工智能学院'))) {
    return '深圳大学人工智能学院 · 大数据系统计算技术国家工程实验室'
  }
  return s
}

export function formatJointClassName(raw) {
  const s = String(raw || '').trim()
  if (!s) return SZU_BRAND.classDisplay
  if (s.includes('人工智能') && !s.includes('计算机与电子')) return s
  const yearMatch = s.match(/(202[4-9])/)
  return yearMatch ? `${yearMatch[1]}级${SZU_BRAND.classDisplay}` : SZU_BRAND.classDisplay
}

export function formatJointMajorName(raw) {
  const s = String(raw || '').trim()
  return !s || s.includes('计算机科学与技术') ? SZU_BRAND.majorDisplay : s
}

function loadSingleImage(src) {
  return new Promise((resolve) => {
    if (typeof Image === 'undefined') return resolve(null)
    const img = new Image()
    img.crossOrigin = 'anonymous'
    img.onload = () => resolve(img)
    img.onerror = () => resolve(null)
    img.src = src
  })
}

export async function loadBrandImagesForCanvas() {
  const [szuWhite, szuRed, ai, bdsc] = await Promise.all([
    loadSingleImage(LOGO_PATHS.szuEmblemWhitePng),
    loadSingleImage(LOGO_PATHS.szuEmblemPng),
    loadSingleImage(LOGO_PATHS.aiEmblem),
    loadSingleImage(LOGO_PATHS.bdscEmblem),
  ])
  return { szuWhite, szuRed, ai, bdsc }
}

export default SZU_BRAND
