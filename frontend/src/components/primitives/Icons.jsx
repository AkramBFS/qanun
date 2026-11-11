// @feature F6.1  Icons - bespoke SVG icon set (20px grid, 1.5px stroke, humanist detail)
// @tests   frontend/tests/Icons.test.jsx
// @demo    npm run dev

/**
 * Bespoke custom SVG icon family for Jurideazor.
 * No third-party icon packages. 20x20 coordinate grid, 1.5px stroke, round caps & joins,
 * slightly soft corners, and one deliberate detail (notch, ribbon, dot, or tear) per glyph.
 *
 * Inputs:
 *   name (string) - Icon identifier.
 *   size (number) - Pixel dimension (16, 20, 24, or 36).
 *   filled (boolean) - Whether active/validated filled treatment is applied.
 *   animated (boolean) - Whether the brand working animation is active.
 *   className (string) - Optional CSS classes.
 *
 * Outputs:
 *   JSX.Element - Inline SVG element.
 *
 * Example:
 *   <Icon name="seal-verified" size={20} filled />
 */
export function Icon({
  name,
  size = 20,
  filled = false,
  animated = false,
  className = '',
  title,
}) {
  const commonProps = {
    width: size,
    height: size,
    viewBox: '0 0 20 20',
    fill: 'none',
    xmlns: 'http://www.w3.org/2000/svg',
    className: `inline-block shrink-0 select-none ${className}`,
    'aria-hidden': title ? undefined : 'true',
    role: title ? 'img' : undefined,
  }

  const strokeProps = {
    stroke: 'currentColor',
    strokeWidth: 1.5,
    strokeLinecap: 'round',
    strokeLinejoin: 'round',
  }

  switch (name) {
    /* Brand mark: section sign with serif loops and tiny accent dot at upper loop */
    case 'section':
    case 'brand':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path
            d="M12.6 4.2C11.7 3.1 9.5 3.1 8.4 4.1C7.3 5.1 7.6 6.8 9.2 7.7L11.2 8.8C12.8 9.7 13.1 11.4 12 12.5C10.9 13.6 8.8 13.5 7.8 12.3"
            {...strokeProps}
            className={animated ? 'animate-pulse' : ''}
          />
          <path
            d="M12.2 7.7C13.3 8.8 13.1 10.7 11.5 11.7L9.3 12.9C7.6 13.8 7.3 15.4 8.4 16.4C9.5 17.4 11.6 17.3 12.5 16.1"
            {...strokeProps}
          />
          <circle cx="13.4" cy="3.8" r="1.15" fill="var(--accent)" />
        </svg>
      )

    /* New question: sheet with folded notch + small spark at corner */
    case 'new-question':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path
            d="M5.5 3.5H11.5L14.5 6.5V15.2C14.5 16 13.9 16.5 13.1 16.5H5.5C4.7 16.5 4.2 16 4.2 15.2V4.8C4.2 4 4.7 3.5 5.5 3.5Z"
            {...strokeProps}
            fill={filled ? 'var(--accent-wash)' : 'none'}
          />
          <path d="M11.3 3.6V6.6H14.3" {...strokeProps} />
          <path d="M15.8 2.6V4.6M14.8 3.6H16.8" {...strokeProps} stroke="var(--accent)" />
        </svg>
      )

    /* Search: lens whose handle curves like a quill */
    case 'search':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <circle
            cx="8.8"
            cy="8.6"
            r="4.8"
            {...strokeProps}
            fill={filled ? 'var(--accent-wash)' : 'none'}
          />
          <path d="M12.3 12.1C13.8 13.4 15.2 15.2 16.4 16.2C15.9 14.5 15.1 13.4 14.1 12.7" {...strokeProps} />
          <circle cx="7.3" cy="7.2" r="0.8" fill="currentColor" />
        </svg>
      )

    /* Library: three spines of different heights, one leaning, ribbon bookmark */
    case 'library':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <rect
            x="3.2"
            y="4.5"
            width="3.2"
            height="12"
            rx="1"
            {...strokeProps}
            fill={filled ? 'var(--accent-wash)' : 'none'}
          />
          <rect x="7.4" y="3.5" width="3.4" height="13" rx="1" {...strokeProps} />
          <path d="M9.1 3.6V7.5L8.3 6.8L7.5 7.5V3.6" {...strokeProps} stroke="var(--accent)" />
          <path
            d="M12.3 5.2L15.2 4.5L16.8 15.8L13.9 16.5L12.3 5.2Z"
            {...strokeProps}
          />
        </svg>
      )

    /* Text graph: three nodes linked, top node larger (norm rank) */
    case 'graph':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <rect
            x="7"
            y="2.8"
            width="6"
            height="4"
            rx="1.4"
            {...strokeProps}
            fill={filled ? 'var(--accent-wash)' : 'none'}
          />
          <rect x="2.8" y="12.5" width="4.8" height="3.6" rx="1.2" {...strokeProps} />
          <rect x="12.4" y="12.5" width="4.8" height="3.6" rx="1.2" {...strokeProps} />
          <path d="M8.8 6.8L5.5 12.5M11.2 6.8L14.5 12.5" {...strokeProps} />
          <circle cx="10" cy="4.8" r="0.85" fill="var(--accent)" />
        </svg>
      )

    /* Collect: tray receiving a page, stacked sheets beneath */
    case 'collect':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M6.2 3.2H13.8V9.2H6.2V3.2Z" {...strokeProps} />
          <path d="M10 5.2V8.4M8.5 7L10 8.5L11.5 7" {...strokeProps} stroke="var(--accent)" />
          <path
            d="M3.5 11.2H7.2L8.4 12.8H11.6L12.8 11.2H16.5V15.5C16.5 16.1 16 16.5 15.4 16.5H4.6C4 16.5 3.5 16.1 3.5 15.5V11.2Z"
            {...strokeProps}
            fill={filled ? 'var(--accent-wash)' : 'none'}
          />
        </svg>
      )

    /* Review: sheet with a circular seal and check */
    case 'review':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path
            d="M4.5 3.5H12.5C13.3 3.5 13.8 4 13.8 4.8V10.2M4.5 3.5C3.8 3.5 3.3 4 3.3 4.8V15.2C3.3 16 3.8 16.5 4.5 16.5H10.2"
            {...strokeProps}
          />
          <path d="M6 6.8H10.8M6 9.6H9.2" {...strokeProps} />
          <circle
            cx="13.6"
            cy="13.6"
            r="3.2"
            {...strokeProps}
            fill={filled ? 'var(--accent)' : 'none'}
          />
          <path
            d="M12.3 13.6L13.2 14.5L15 12.7"
            {...strokeProps}
            stroke={filled ? 'var(--canvas)' : 'var(--accent)'}
          />
        </svg>
      )

    /* Evaluation: ruler with one highlighted tick */
    case 'eval':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <rect
            x="2.8"
            y="6.2"
            width="14.4"
            height="7.6"
            rx="1.8"
            {...strokeProps}
            fill={filled ? 'var(--accent-wash)' : 'none'}
          />
          <path d="M6 6.4V9.2M9.5 6.4V11.2M13 6.4V9.2" {...strokeProps} />
          <circle cx="9.5" cy="12.2" r="1" fill="var(--accent)" />
        </svg>
      )

    /* Folder: folder with a ribbon tab */
    case 'folder':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path
            d="M3.2 5.6C3.2 4.8 3.8 4.2 4.6 4.2H7.8L9.4 5.8H15.4C16.2 5.8 16.8 6.4 16.8 7.2V14.6C16.8 15.4 16.2 16 15.4 16H4.6C3.8 16 3.2 15.4 3.2 14.6V5.6Z"
            {...strokeProps}
            fill={filled ? 'var(--accent-wash)' : 'none'}
          />
          <path d="M12.8 5.8V9.6L14 8.8L15.2 9.6V5.8" {...strokeProps} stroke="var(--accent)" />
        </svg>
      )

    /* Pipeline inspection: stacked stage lines under a lens */
    case 'pipeline':
    case 'under-hood':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M3.5 6H11.5M3.5 10H9.5M3.5 14H10.5" {...strokeProps} />
          <circle
            cx="13.2"
            cy="10.5"
            r="3.3"
            {...strokeProps}
            fill={filled ? 'var(--accent-wash)' : 'none'}
          />
          <path d="M15.6 12.9L17.2 14.5" {...strokeProps} stroke="var(--accent)" />
        </svg>
      )

    /* Time Machine: half-dial with scrub thumb */
    case 'time-machine':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M3.2 14.2C3.2 9.8 6.2 6.5 10 6.5C13.8 6.5 16.8 9.8 16.8 14.2" {...strokeProps} />
          <path d="M3 14.2H17" {...strokeProps} />
          <path d="M10 14.2L12.4 8.8" {...strokeProps} stroke="var(--accent)" />
          <circle
            cx="12.4"
            cy="8.8"
            r="1.6"
            fill={filled ? 'var(--accent)' : 'var(--raised)'}
            stroke="var(--accent)"
            strokeWidth="1.4"
          />
        </svg>
      )

    /* Citation / receipt: ticket with serrated (torn) lower edge */
    case 'citation':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path
            d="M4.5 3.5H15.5V15.8L13.7 14.6L11.9 15.8L10 14.6L8.1 15.8L6.3 14.6L4.5 15.8V3.5Z"
            {...strokeProps}
            fill={filled ? 'var(--accent-wash)' : 'none'}
          />
          <path d="M7.2 7H12.8M7.2 10H11.2" {...strokeProps} />
          <circle cx="12.6" cy="10" r="0.9" fill="var(--accent)" />
        </svg>
      )

    /* Version: two offset sheets with short arc arrow */
    case 'version':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <rect x="3.5" y="5.5" width="8.5" height="10.5" rx="1.5" {...strokeProps} />
          <path
            d="M8 3.8H14.8C15.6 3.8 16.2 4.4 16.2 5.2V13.5"
            {...strokeProps}
          />
          <path d="M9.5 9.8C10.8 8.5 12.5 8.5 13.8 9.8" {...strokeProps} stroke="var(--accent)" />
        </svg>
      )

    /* Redline / Compare: sheet with one struck line and one underlined line */
    case 'redline':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <rect
            x="3.8"
            y="3.2"
            width="12.4"
            height="13.6"
            rx="1.8"
            {...strokeProps}
            fill={filled ? 'var(--accent-wash)' : 'none'}
          />
          <path d="M6.4 7.5H13.6" stroke="var(--rouille)" strokeWidth="1.5" strokeLinecap="round" />
          <path d="M6.4 11.2H13.6" {...strokeProps} />
          <path d="M6.4 13.2H13.6" stroke="var(--accent)" strokeWidth="1.5" strokeLinecap="round" />
        </svg>
      )

    /* Verified seal: circle with check and tiny notches around. Filled = human validated, hollow = unvalidated */
    case 'seal-verified':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <circle
            cx="10"
            cy="10"
            r="6.2"
            fill={filled ? 'var(--accent)' : 'none'}
            stroke="var(--accent)"
            strokeWidth="1.5"
          />
          <path
            d="M10 2.3V3.4M10 16.6V17.7M2.3 10H3.4M16.6 10H17.7"
            stroke="var(--accent)"
            strokeWidth="1.4"
            strokeLinecap="round"
          />
          <path
            d="M7.4 10.1L9.2 11.9L12.8 8.2"
            stroke={filled ? 'var(--canvas)' : 'var(--accent)'}
            strokeWidth="1.6"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      )

    /* Norm rank: stepped bars decreasing in width */
    case 'norm-rank':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M3.5 5.5H16.5" {...strokeProps} stroke="var(--accent)" />
          <path d="M5.2 9.5H14.8" {...strokeProps} />
          <path d="M7 13.5H13" {...strokeProps} />
        </svg>
      )

    /* Circular / interpretation: sheet drawn with dashed outline */
    case 'circulaire':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <rect
            x="4.2"
            y="3.5"
            width="11.6"
            height="13"
            rx="1.8"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeDasharray="2.5 2.2"
          />
          <path d="M7.2 8H12.8M7.2 11.2H11" {...strokeProps} />
        </svg>
      )

    /* Abrogated: sheet with clean diagonal cut */
    case 'abroge':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <rect x="4.2" y="3.5" width="11.6" height="13" rx="1.8" {...strokeProps} />
          <path d="M3.2 15.8L16.8 4.2" stroke="var(--rouille)" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
      )

    /* Calculator: receipt paper curling, with equals sign */
    case 'calculator':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path
            d="M5 3.5H14.5C15.3 3.5 15.8 4.2 15.8 5V14.2C15.8 15.5 14.7 16.5 13.4 16.5H6.2C5.2 16.5 4.4 15.7 4.4 14.7V4.2C4.4 3.8 4.7 3.5 5 3.5Z"
            {...strokeProps}
            fill={filled ? 'var(--accent-wash)' : 'none'}
          />
          <path d="M7.5 8.5H12.5M7.5 11.5H12.5" {...strokeProps} stroke="var(--accent)" />
        </svg>
      )

    /* Rule: small branch (if -> then) */
    case 'rule':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <circle cx="5" cy="6" r="1.8" {...strokeProps} />
          <circle cx="5" cy="14" r="1.8" {...strokeProps} />
          <circle cx="15" cy="10" r="2" {...strokeProps} fill="var(--accent-wash)" />
          <path d="M6.8 6.5L13 9.3M6.8 13.5L13 10.7" {...strokeProps} />
        </svg>
      )

    /* Confidence: four tapering columns */
    case 'confidence':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M4.5 15V12.5M8.2 15V10.2M11.8 15V7.8M15.5 15V5" {...strokeProps} />
          <circle cx="15.5" cy="5" r="1" fill="var(--accent)" />
        </svg>
      )

    /* Source page: sheet with page-number tab */
    case 'source-page':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <rect x="4" y="3.2" width="11.5" height="13.6" rx="1.6" {...strokeProps} />
          <path d="M12 6.2H16.8V10.2H12" {...strokeProps} fill="var(--accent-wash)" />
          <path d="M6.8 8.2H10M6.8 11.5H11.5" {...strokeProps} />
        </svg>
      )

    /* Refusal / no result: empty bracket pair [ ] */
    case 'refusal':
    case 'empty-brackets':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M7.5 4.2H4.5V15.8H7.5" {...strokeProps} />
          <path d="M12.5 4.2H15.5V15.8H12.5" {...strokeProps} />
          <circle cx="10" cy="10" r="1" fill="var(--text-3)" />
        </svg>
      )

    /* Clarifying question: sheet with two dots */
    case 'clarifying':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <rect x="4.2" y="3.5" width="11.6" height="13" rx="1.8" {...strokeProps} />
          <circle cx="8.2" cy="10" r="1.2" fill="var(--ardoise)" />
          <circle cx="11.8" cy="10" r="1.2" fill="var(--ardoise)" />
        </svg>
      )

    /* Model actor marker: small four-point spark */
    case 'actor-model':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path
            d="M10 3.2L11.6 8.4L16.8 10L11.6 11.6L10 16.8L8.4 11.6L3.2 10L8.4 8.4L10 3.2Z"
            {...strokeProps}
            fill={filled ? 'var(--ambre-wash)' : 'none'}
          />
        </svg>
      )

    /* Code actor marker: small square brackets */
    case 'actor-code':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M7.2 5.2L4.2 10L7.2 14.8M12.8 5.2L15.8 10L12.8 14.8" {...strokeProps} />
          <circle cx="10" cy="10" r="1" fill="var(--accent)" />
        </svg>
      )

    /* Settings sliders */
    case 'settings':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M3.5 6.5H16.5M3.5 13.5H16.5" {...strokeProps} />
          <circle cx="7.5" cy="6.5" r="2" fill="var(--raised)" {...strokeProps} />
          <circle cx="12.8" cy="13.5" r="2" fill="var(--raised)" {...strokeProps} />
        </svg>
      )

    /* Sidebar toggle */
    case 'sidebar-toggle':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <rect x="3" y="3.8" width="14" height="12.4" rx="2" {...strokeProps} />
          <path d="M7.8 3.8V16.2" {...strokeProps} />
        </svg>
      )

    /* Pane split toggle */
    case 'pane-toggle':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <rect x="3" y="3.8" width="14" height="12.4" rx="2" {...strokeProps} />
          <path d="M12.2 3.8V16.2" {...strokeProps} />
        </svg>
      )

    /* Maximise / Restore */
    case 'maximise':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M12.2 3.8H16.2V7.8M7.8 16.2H3.8V12.2M16.2 3.8L11.5 8.5M3.8 16.2L8.5 11.5" {...strokeProps} />
        </svg>
      )

    /* Send arrow: thin shaft with tapered stem */
    case 'send':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M10 15.5V4.8M10 4.8L5.6 9.2M10 4.8L14.4 9.2" {...strokeProps} />
        </svg>
      )

    /* Stop square inside ring */
    case 'stop':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <circle cx="10" cy="10" r="6.8" {...strokeProps} />
          <rect x="7.5" y="7.5" width="5" height="5" rx="1" fill="currentColor" />
        </svg>
      )

    /* Plus */
    case 'plus':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M10 4.5V15.5M4.5 10H15.5" {...strokeProps} />
        </svg>
      )

    /* Minus */
    case 'minus':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M4.5 10H15.5" {...strokeProps} />
        </svg>
      )

    /* Close X */
    case 'close':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M5.5 5.5L14.5 14.5M14.5 5.5L5.5 14.5" {...strokeProps} />
        </svg>
      )

    /* Chevron down / right / left */
    case 'chevron-down':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M5.5 7.8L10 12.3L14.5 7.8" {...strokeProps} />
        </svg>
      )

    case 'chevron-right':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M7.8 5.5L12.3 10L7.8 14.5" {...strokeProps} />
        </svg>
      )

    case 'chevron-left':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M12.2 5.5L7.7 10L12.2 14.5" {...strokeProps} />
        </svg>
      )

    /* Copy */
    case 'copy':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <rect x="7.2" y="7.2" width="8.8" height="9.2" rx="1.6" {...strokeProps} />
          <path d="M12.8 7.2V5.2C12.8 4.3 12.1 3.6 11.2 3.6H5.6C4.7 3.6 4 4.3 4 5.2V11.6C4 12.5 4.7 13.2 5.6 13.2H7.2" {...strokeProps} />
        </svg>
      )

    /* Export */
    case 'export':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M10 3.8V12.2M10 3.8L6.8 7M10 3.8L13.2 7" {...strokeProps} />
          <path d="M4.2 12.5V15.2C4.2 15.9 4.8 16.5 5.5 16.5H14.5C15.2 16.5 15.8 15.9 15.8 15.2V12.5" {...strokeProps} />
        </svg>
      )

    /* Sun / Moon */
    case 'sun':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <circle cx="10" cy="10" r="3.4" {...strokeProps} />
          <path d="M10 3V4.6M10 15.4V17M3 10H4.6M15.4 10H17M5.1 5.1L6.2 6.2M13.8 13.8L14.9 14.9M14.9 5.1L13.8 6.2M6.2 13.8L5.1 14.9" {...strokeProps} />
        </svg>
      )

    case 'moon':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path
            d="M14.8 12.6C13.8 13.1 12.7 13.3 11.5 13.1C8.6 12.6 6.6 9.8 7.1 6.9C7.3 5.8 7.8 4.8 8.6 4.1C5.9 4.6 3.9 7 3.9 9.9C3.9 13.3 6.6 16 10 16C12.2 16 14.1 14.6 14.8 12.6Z"
            {...strokeProps}
          />
        </svg>
      )

    /* Lock (for robots.txt blocked sources E02) */
    case 'lock':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <rect x="4.8" y="9" width="10.4" height="7.5" rx="1.8" {...strokeProps} />
          <path d="M7.2 9V6.6C7.2 5 8.4 3.8 10 3.8C11.6 3.8 12.8 5 12.8 6.6V9" {...strokeProps} />
        </svg>
      )

    /* Check / Warning / Dots */
    case 'check':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M4.8 10.5L8.3 14L15.2 6.5" {...strokeProps} />
        </svg>
      )

    case 'warning':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <path d="M10 3.8L16.5 15.5H3.5L10 3.8Z" {...strokeProps} />
          <path d="M10 8.2V11.4" {...strokeProps} />
          <circle cx="10" cy="13.6" r="0.8" fill="currentColor" />
        </svg>
      )

    case 'dots':
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <circle cx="5.2" cy="10" r="1.2" fill="currentColor" />
          <circle cx="10" cy="10" r="1.2" fill="currentColor" />
          <circle cx="14.8" cy="10" r="1.2" fill="currentColor" />
        </svg>
      )

    default:
      return (
        <svg {...commonProps}>
          {title && <title>{title}</title>}
          <circle cx="10" cy="10" r="5" {...strokeProps} />
        </svg>
      )
  }
}
