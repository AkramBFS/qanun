// @feature F6.1  frTypography - enforces French typographic spaces, guillemets, and number formatting
// @tests   frontend/tests/frTypography.test.js
// @demo    npm run dev

/**
 * Format UI microcopy according to French typographic conventions (§5.2):
 * - Non-breaking space (\u00A0) before : ; ! ? and inside « guillemets »
 * - Non-breaking space between "art." / "n°" and the following identifier
 * - Note: never alter verbatim corpus quotes; only apply to UI strings.
 *
 * Inputs:
 *   text (string) - Raw French UI string.
 *
 * Outputs:
 *   string - Typographically formatted string.
 *
 * Example:
 *   formatFr("Date : art. 12") -> "Date\u00A0: art.\u00A012"
 */
export function formatFr(text) {
  if (!text || typeof text !== 'string') return text ?? ''
  return text
    .replace(/\s+([:;!?])/g, '\u00A0$1')
    .replace(/«\s+/g, '«\u00A0')
    .replace(/\s+»/g, '\u00A0»')
    .replace(/\b(art\.|Art\.|n°|N°|p\.)\s+/g, '$1\u00A0')
}

/**
 * Format integers or decimals with French decimal comma and narrow no-break space
 * for numbers >= 1 000 (§5.2).
 *
 * Inputs:
 *   num (number | string) - Numeric value.
 *
 * Outputs:
 *   string - Formatted French number.
 *
 * Example:
 *   formatFrNumber(1250.5) -> "1\u202F250,5"
 */
export function formatFrNumber(num) {
  if (typeof num === 'string') return num
  if (num === null || num === undefined || Number.isNaN(num)) return '—'
  const parts = String(num).split('.')
  const intPart = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, '\u202F')
  return parts.length > 1 ? `${intPart},${parts[1]}` : intPart
}

/**
 * Detect potential personal data patterns (email, phone, NIN-like numbers) in user input (E22).
 *
 * Inputs:
 *   input (string) - User question text.
 *
 * Outputs:
 *   boolean - True if personal data pattern is suspected.
 *
 * Example:
 *   detectPersonalData("Mon mail est test@example.com") -> true
 */
export function detectPersonalData(input) {
  if (!input) return false
  const emailRegex = /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/
  const phoneRegex = /\b(?:0[567]\d{8}|\+213\s?\d{8,9})\b/
  const longIdRegex = /\b\d{12,18}\b/
  return emailRegex.test(input) || phoneRegex.test(input) || longIdRegex.test(input)
}

/**
 * Detect non-French input heuristic (English or Arabic scripts) for E19 calm notice.
 *
 * Inputs:
 *   input (string) - User question text.
 *
 * Outputs:
 *   boolean - True if input appears non-French.
 *
 * Example:
 *   detectUnsupportedLanguage("What is the law?") -> true
 */
export function detectUnsupportedLanguage(input) {
  if (!input || input.trim().length < 6) return false
  const arabicScript = /[\u0600-\u06FF]/
  if (arabicScript.test(input)) return true
  const englishMarkers = /\b(what|how|when|where|does|the|employment|notice|period|law|in)\b/i
  const frenchMarkers = /\b(que|quel|quelle|comment|dans|pour|sur|droit|travail|contrat|loi|article|est)\b/i
  return englishMarkers.test(input) && !frenchMarkers.test(input)
}

/**
 * Extract an explicit 4-digit year (1962..2099) from question text (§7.2).
 *
 * Inputs:
 *   input (string) - Question text.
 *
 * Outputs:
 *   object | null - { year: number, invalidFuture: boolean, before1962: boolean }
 *
 * Example:
 *   detectYearInQuestion("En 1993, quelle règle ?") -> { year: 1993, invalidFuture: false }
 */
export function detectYearInQuestion(input) {
  if (!input) return null
  const match = input.match(/\b(19\d{2}|20\d{2})\b/)
  if (!match) return null
  const year = parseInt(match[1], 10)
  return {
    year,
    invalidFuture: year > 2026,
    before1962: year < 1962,
  }
}

/**
 * Centralised French UI strings (§1.2).
 */
export const UI_STRINGS = {
  appName: 'Jurideazor',
  emptyHeadline: '«\u00A0Que disent les textes\u00A0?\u00A0»',
  emptySubtitle: 'Chaque phrase de la réponse renvoie à un article, une version et une page source.',
  composerPlaceholder: 'Posez votre question sur le droit du travail… · @ pour citer un texte · / pour les actions',
  savedToBrowser: 'Enregistré sur ce navigateur',
  underTheHood: 'Sous le capot',
  personalDataWarning:
    'Évitez de saisir des données personnelles\u00A0: les échanges avec le moteur gratuit peuvent être conservés par le fournisseur.',
  languageNotice: 'Seul le français est pris en charge pour le moment.',
  refusalHeadline: 'Aucune règle trouvée dans le corpus.',
  refusalFooter: "Le moteur n'invente rien\u00A0: sans texte pour appuyer une réponse, il s'abstient.",
  retrievalOnlyBanner: 'Moteur de rédaction indisponible — voici les textes trouvés.',
  maintenanceMessage: "Maintenance en cours — la base ou l'index n'est pas disponible.",
  emptyCorpusMessage: 'Le corpus est vide.',
}
