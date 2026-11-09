import { Icon } from '../primitives/Icons'
import {
  RankDot,
  EntityChip,
  JuriCard,
  Callout,
  StatusPill,
  ConfidenceMeter,
  SignatureScrollPane,
} from '../primitives/Primitives'

const ALL_ICON_NAMES = [
  { name: 'section', label: '§ Marque / Article' },
  { name: 'new-question', label: 'Nouvelle question' },
  { name: 'search', label: 'Rechercher' },
  { name: 'library', label: 'Bibliothèque' },
  { name: 'graph', label: 'Graphe des textes' },
  { name: 'collect', label: 'Collecte' },
  { name: 'review', label: 'Revue' },
  { name: 'eval', label: 'Évaluation' },
  { name: 'dossier', label: 'Dossier' },
  { name: 'under-hood', label: 'Sous le capot' },
  { name: 'time-machine', label: 'Time Machine' },
  { name: 'citation', label: 'Reçu / Citation' },
  { name: 'version', label: 'Version' },
  { name: 'redline', label: 'Comparatif / Redline' },
  { name: 'seal-verified', label: 'Sceau vérifié' },
  { name: 'norm-rank', label: 'Rang de norme' },
  { name: 'circulaire', label: 'Circulaire (pointillé)' },
  { name: 'abroge', label: 'Abrogé' },
  { name: 'calculator', label: 'Calcul / Ruban' },
  { name: 'rule', label: 'Règle (Si → Alors)' },
  { name: 'confidence', label: 'Confiance' },
  { name: 'source-page', label: 'Page source' },
  { name: 'refusal', label: 'Aucun résultat [ ]' },
  { name: 'clarifying', label: 'Question en attente' },
  { name: 'actor-model', label: 'Étape Modèle' },
  { name: 'actor-code', label: 'Étape Code' },
  { name: 'lock', label: 'Verrouillé (robots.txt)' },
  { name: 'settings', label: 'Réglages' },
]

// @feature F6.1  GalleryPage - living design system gallery showing tokens, typography, custom icons at 16/20/24px, chips, callouts, and meters (§20.2)
// @tests   frontend/tests/GalleryPage.test.jsx
// @demo    npm run dev
export function GalleryPage({
  theme,
  onToggleTheme,
  greyscaleMode,
  onToggleGreyscale,
}) {
  return (
    <SignatureScrollPane className="p-6 max-w-[1280px] mx-auto w-full space-y-8">
      {/* Header */}
      <div className="flex items-end justify-between gap-4 flex-wrap pb-4 border-b border-[var(--hairline)]">
        <div>
          <div className="small-caps-label mb-1">SYSTÈME DE DESIGN (§5 & §20.2)</div>
          <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
            Galerie vivante des fondations et primitives
          </h1>
          <p className="text-[14px] text-[var(--text-2)]">
            Inspectez les jetons de couleur, l&apos;échelle typographique, les 28 icônes SVG sur-mesure (16/20/24px) et l&apos;indépendance à la couleur (audit niveaux de gris).
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onToggleGreyscale}
            className={`h-9 px-3.5 rounded-[8px] border text-[13px] cursor-pointer ${
              greyscaleMode
                ? 'bg-[var(--text-1)] text-[var(--canvas)] border-[var(--text-1)] font-medium'
                : 'bg-[var(--raised)] text-[var(--text-1)] border-[var(--hairline)]'
            }`}
          >
            {greyscaleMode ? 'Audit niveaux de gris : ACTIF' : 'Tester en niveaux de gris (§18)'}
          </button>
          <button
            type="button"
            onClick={onToggleTheme}
            className="h-9 px-3.5 rounded-[8px] bg-[var(--raised)] border border-[var(--hairline)] text-[13px] text-[var(--text-1)] inline-flex items-center gap-2 cursor-pointer"
          >
            <Icon name={theme === 'dark' ? 'sun' : 'moon'} size={15} />
            <span>Thème : {theme === 'dark' ? 'Sombre' : 'Clair'}</span>
          </button>
        </div>
      </div>

      {/* 1. Surfaces, Accent & Semantic Tones (§5.1) */}
      <JuriCard icon="norm-rank" label="1 · JETONS DE COULEUR ET RANGS DE NORME (§5.1)">
        <div className="space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2.5 text-[12px]">
            {[
              { name: 'canvas', varName: 'var(--canvas)' },
              { name: 'sidebar', varName: 'var(--sidebar)' },
              { name: 'raised', varName: 'var(--raised)' },
              { name: 'sunken', varName: 'var(--sunken)' },
              { name: 'accent (vert d’encre)', varName: 'var(--accent)' },
              { name: 'rouille', varName: 'var(--rouille)' },
              { name: 'ambre', varName: 'var(--ambre)' },
              { name: 'ardoise', varName: 'var(--ardoise)' },
            ].map((sw) => (
              <div
                key={sw.name}
                className="p-2 rounded-[8px] border border-[var(--hairline)] bg-[var(--raised)] space-y-1.5"
              >
                <div
                  className="h-10 w-full rounded-[6px] border border-[var(--hairline)]"
                  style={{ backgroundColor: sw.varName }}
                />
                <div className="font-mono-code text-[11px] text-[var(--text-1)] truncate">
                  {sw.name}
                </div>
              </div>
            ))}
          </div>

          <div className="pt-2 border-t border-[var(--hairline)] flex items-center gap-4 flex-wrap text-[13px]">
            <span className="small-caps-label">HIÉRARCHIE DES NORMES :</span>
            <span className="inline-flex items-center gap-1.5">
              <RankDot rank={1} /> Rang 1 · Constitution (double anneau)
            </span>
            <span className="inline-flex items-center gap-1.5">
              <RankDot rank={2} /> Rang 2 · Loi / Ordonnance
            </span>
            <span className="inline-flex items-center gap-1.5">
              <RankDot rank={3} /> Rang 3 · Décret
            </span>
            <span className="inline-flex items-center gap-1.5">
              <RankDot rank={4} /> Rang 4 · Arrêté
            </span>
            <span className="inline-flex items-center gap-1.5">
              <RankDot rank={5} /> Rang 5 · Circulaire (pointillé · Interprétation)
            </span>
          </div>
        </div>
      </JuriCard>

      {/* 2. Bespoke Custom SVG Icon Set at 16px, 20px, 24px (§5.5) */}
      <JuriCard
        icon="section"
        label="2 · JEU D'ICÔNES SVG SUR-MESURE À 16PX, 20PX ET 24PX (AUCUNE LIBRAIRIE EXTERNE, §5.5)"
      >
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-7 gap-3">
          {ALL_ICON_NAMES.map((ic) => (
            <div
              key={ic.name}
              className="p-3 rounded-[10px] bg-[var(--sunken)] border border-[var(--hairline)] flex flex-col items-center gap-2 text-center"
            >
              <div className="flex items-end gap-2.5 text-[var(--text-1)]">
                <Icon name={ic.name} size={16} />
                <Icon name={ic.name} size={20} />
                <Icon name={ic.name} size={24} filled />
              </div>
              <div className="text-[11.5px] font-medium text-[var(--text-2)]">{ic.label}</div>
              <div className="font-mono-code text-[10px] text-[var(--text-3)]">{ic.name}</div>
            </div>
          ))}
        </div>
      </JuriCard>

      {/* 3. Entity Chips, Status Pills & Confidence Meter */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <JuriCard icon="citation" label="3 · PASTILLES D'ENTITÉS ET DE STATUT (§8.4)">
          <div className="space-y-4">
            <div className="space-y-1.5">
              <div className="small-caps-label">ENTITY CHIPS (22PX, RAYON 6PX)</div>
              <div className="flex flex-wrap gap-2">
                <EntityChip variant="texte" rank={1} label="Constitution" />
                <EntityChip variant="texte" rank={2} label="Loi ‹n› (90-11 FAKE)" />
                <EntityChip variant="texte" rank={5} label="Circulaire ‹n-circ›" />
                <EntityChip variant="article" label="Loi ‹n› · art. ‹n›" />
                <EntityChip variant="date" label="12 mars 1993" />
                <EntityChip variant="page" label="JO n° ‹n› · p. ‹n›" />
                <EntityChip variant="concept" label="‹concept-rupture›" />
                <EntityChip variant="resultat" label="‹résultat› ‹unité›" />
              </div>
            </div>

            <div className="space-y-1.5 pt-2 border-t border-[var(--hairline)]">
              <div className="small-caps-label">STATUS PILLS (GLYPHE + MOT)</div>
              <div className="flex flex-wrap gap-2">
                <StatusPill status="en_vigueur" />
                <StatusPill status="partiellement_modifie" />
                <StatusPill status="abroge" />
                <StatusPill status="bloque" />
                <StatusPill status="ocr_faible" />
                <StatusPill status="ignoree" label="Ignorée (hachurée E25)" />
              </div>
            </div>
          </div>
        </JuriCard>

        <JuriCard icon="confidence" label="4 · JAUGES DE CONFIANCE (§5.1 & §8.2)">
          <div className="space-y-5">
            <ConfidenceMeter
              level={4}
              label="Élevée"
              signals={[{ label: 'Vérification', value: '6/6 du premier coup' }]}
            />
            <div className="pt-3 border-t border-[var(--hairline)]">
              <ConfidenceMeter
                level={2}
                label="Réservée"
                capped
                capReason="Plafonnée (source unique : circulaire)"
                signals={[{ label: 'Circulaire impliquée', value: 'oui (plafond 2/4)' }]}
              />
            </div>
          </div>
        </JuriCard>
      </div>

      {/* 5. Six Legal Callout Types (§8.4) */}
      <JuriCard icon="seal-verified" label="5 · LES SIX ENCADRÉS JURIDIQUES TONALS (§8.4)">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <Callout
            type="note"
            body="Note d'information générale sur la structure de l'article ‹n›."
          />
          <Callout
            type="date_reference"
            body="Réponse établie à la date du 12 mars 1993."
          />
          <Callout
            type="version_recente"
            body="Une version plus récente existe : remplacée le 1er juillet 2004 par ‹texte›."
          />
          <Callout
            type="abroge"
            body="Article abrogé le 1er janvier 2000 par ‹texte›."
          />
          <Callout
            type="interpretation"
            body="Circulaire : simple interprétation de l'administration, jamais une règle."
          />
          <Callout
            type="conflit_normes"
            body="Deux textes divergent ; le texte de rang supérieur l'emporte."
          />
        </div>
      </JuriCard>
    </SignatureScrollPane>
  )
}
