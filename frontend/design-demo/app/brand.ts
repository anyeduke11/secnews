/** 系统名称唯一配置源：品牌位、页签标题与文档口径均引用此常量。 */
export const APP_BRAND = 'SecNews工作台'
export const DESIGN_SYSTEM_NAME = 'SecNews 设计体系'

export function appPageTitle(pageLabel: string): string {
  return `${pageLabel} · ${APP_BRAND}`
}
