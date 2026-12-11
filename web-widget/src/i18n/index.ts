export type Locale = 'en_US' | 'ar_SA';

export interface WidgetStrings {
  title: string;
  subtitle: string;
  placeholder: string;
  send: string;
  welcome: string;
  languageLabel: string;
  quickRepliesHeading: string;
  quickReplies: string[];
  /** M3-T3.6/T3.8 新增 */
  toolStep: string;
  sources: string;
  reconnecting: string;
  offline: string;
  errorGeneric: string;
  /** 查件卡片（T3.6） */
  trackingTitle: string;
  estimatedDelivery: string;
}

export const RTL_LOCALES: ReadonlySet<Locale> = new Set<Locale>(['ar_SA']);

export const I18N: Record<Locale, WidgetStrings> = {
  en_US: {
    title: 'Support',
    subtitle: 'We usually reply in a few seconds',
    placeholder: 'Type your message…',
    send: 'Send',
    welcome: 'Hi! I am the XX Logistics assistant. How can I help you today?',
    languageLabel: 'Language',
    quickRepliesHeading: 'Quick replies',
    quickReplies: ['Track my shipment', 'Delivery time', 'Shipping restrictions'],
    toolStep: 'Checking',
    sources: 'Sources',
    reconnecting: 'Connection lost — syncing your messages…',
    offline: 'You seem to be offline. Please check your connection and try again.',
    errorGeneric: 'Something went wrong. Please try again.',
    trackingTitle: 'Shipment',
    estimatedDelivery: 'Estimated delivery',
  },
  ar_SA: {
    title: 'الدعم',
    subtitle: 'عادةً ما نرد خلال ثوانٍ',
    placeholder: 'اكتب رسالتك…',
    send: 'إرسال',
    welcome: 'مرحباً! أنا مساعد XX Logistics. كيف يمكنني مساعدتك اليوم؟',
    languageLabel: 'اللغة',
    quickRepliesHeading: 'ردود سريعة',
    quickReplies: ['تتبع شحنتي', 'وقت التسليم', 'قيود الشحن'],
    toolStep: 'جارٍ التحقق',
    sources: 'المصادر',
    reconnecting: 'انقطع الاتصال — جارٍ مزامنة رسائلك…',
    offline: 'يبدو أنك غير متصل. تحقق من اتصالك وحاول مجدداً.',
    errorGeneric: 'حدث خطأ ما. يرجى المحاولة مرة أخرى.',
    trackingTitle: 'الشحنة',
    estimatedDelivery: 'التسليم المتوقع',
  },
};

export function isLocale(v: string): v is Locale {
  return v === 'en_US' || v === 'ar_SA';
}