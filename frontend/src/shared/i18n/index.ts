import { en, type Dictionary } from './en'

export type Locale = 'en'

const dictionaries: Record<Locale, Dictionary> = {
  en,
}

export function useTranslation(locale: Locale = 'en'): Dictionary {
  return dictionaries[locale]
}
