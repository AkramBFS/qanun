// @feature F6.1  glossary - legal terms of art mapping between English and French original terms (Sec. 3)
// @tests   frontend/tests/i18n.test.js
// @demo    npm run dev

export const LEGAL_GLOSSARY = {
  loi: {
    en: 'Law (loi)',
    fr: 'Loi',
    tooltipEn: 'Law (loi) — Rank 2 legislative act adopted by Parliament',
    tooltipFr: 'Loi — Acte législatif de rang 2',
  },
  ordonnance: {
    en: 'Ordinance (ordonnance)',
    fr: 'Ordonnance',
    tooltipEn: 'Ordinance (ordonnance) — Rank 2 act with legislative force',
    tooltipFr: 'Ordonnance — Texte de valeur législative (rang 2)',
  },
  decret: {
    en: 'Decree (décret)',
    fr: 'Décret',
    tooltipEn: 'Decree (décret) — Rank 3 regulatory text implementing a law',
    tooltipFr: "Décret — Texte réglementaire d'application (rang 3)",
  },
  arrete: {
    en: 'Order (arrêté)',
    fr: 'Arrêté',
    tooltipEn: 'Order (arrêté) — Rank 4 ministerial regulatory order',
    tooltipFr: 'Arrêté ministériel (rang 4)',
  },
  circulaire: {
    en: 'Circular (circulaire)',
    fr: 'Circulaire',
    tooltipEn: 'Circular (circulaire) — Rank 5 administrative interpretation, never a binding rule',
    tooltipFr: "Circulaire — Interprétation de l'administration, jamais une règle (rang 5)",
  },
  jo: {
    en: 'Official Gazette (Journal officiel)',
    fr: 'Journal officiel (JORADP)',
    tooltipEn: 'Official Gazette of the Algerian Republic (Journal officiel / JORADP)',
    tooltipFr: 'Journal officiel de la République algérienne (JORADP)',
  },
}
