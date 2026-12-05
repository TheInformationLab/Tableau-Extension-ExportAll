import React, { useLayoutEffect, useRef, useState } from 'react';
import '@fontsource/open-sans/400.css';
import '@fontsource/open-sans/600.css';
import './ExportBtn.css';

/*
 * Accessible "Download data" button for the Ontario Ministry of Labour,
 * Immigration, Training and Skills Development dashboards.
 *
 * Styling follows the Ontario Design System primary button, with the
 * ministry's requested colour (#0066CC), Open Sans 16 pt (21.33px) text.
 * When a zone is too narrow for the full label (some phone layouts), the
 * button shows a short label ("Download" / "Télécharger") at the same size;
 * the accessible name always keeps the full label.
 *
 * Accessibility (AODA / WCAG 2.0 AA, plus 2.1/2.2 target size and focus):
 *  - native <button>: keyboard operable (Enter / Space), correct role
 *  - white on #0066CC = 5.57:1 contrast (AA needs 4.5:1)
 *  - hover #004C99 (8.6:1) and active #003D7A (10.7:1) keep contrast
 *  - 48px minimum height target (WCAG 2.5.5 / 2.5.8)
 *  - visible 4px focus ring (#009ADB, as in the Ontario Design System) on :focus-visible
 *  - accessible name starts with the visible label (WCAG 2.5.3 Label in Name)
 *    and adds the file name and type, so each button on a dashboard is unique
 *  - aria-disabled instead of the disabled attribute, so the button stays
 *    reachable by keyboard and readable by screen readers while it loads
 *  - label never changes; a hidden polite live region tells screen-reader
 *    users when the Excel file has started downloading
 *  - forced-colors (Windows High Contrast) keeps a visible border
 */
function ExportBtn(props) {
  const label = (props.label || 'Download data').replace(/\s+/g, ' ').trim();
  const filename = (props.filename || '').replace(/\s+/g, ' ').trim();
  const busy = props.busy === true;
  const unavailable = props.disabled === true;

  const fr = props.lang === 'fr';
  const fileType = fr ? 'fichier Excel' : 'Excel file';
  const accessibleName = filename
    ? `${label}${fr ? ' : ' : ': '}${filename}, ${fileType}`
    : `${label}, ${fileType}`;

  const btnRef = useRef(null);
  const [short, setShort] = useState(false);
  const shortLabel = fr ? 'Télécharger' : 'Download';
  useLayoutEffect(() => {
    const fit = () => {
      const b = btnRef.current;
      if (!b) return;
      setShort(false);
      requestAnimationFrame(() => { if (b.scrollWidth > b.clientWidth + 1) setShort(true); });
    };
    fit();
    window.addEventListener('resize', fit);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);
    return () => window.removeEventListener('resize', fit);
  }, [label]);

  const handleClick = (e) => {
    if (unavailable || busy) {
      e.preventDefault(); // ignore clicks until ready / while the file is built
      return;
    }
    props.export();
  };

  return (
    <div className="on-export">
      <button
        type="button"
        className="on-export__button"
        lang={fr ? 'fr' : 'en'}
        aria-label={accessibleName}
        aria-disabled={unavailable ? 'true' : 'false'}
        onClick={handleClick}
        ref={btnRef}
      >
        {short ? shortLabel : label}
      </button>
      <span className="on-export__status" role="status" aria-live="polite" lang={fr ? 'fr' : 'en'}>
        {props.statusMessage || ''}
      </span>
    </div>
  );
}

export default ExportBtn;
