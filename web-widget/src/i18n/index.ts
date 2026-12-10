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
  },
};

export function isLocale(v: string): v is Locale {
  return v === 'en_US' || v === 'ar_SA';
}