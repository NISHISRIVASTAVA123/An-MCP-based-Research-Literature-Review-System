import React from 'react';

interface MathFormulaProps {
  latex?: string;
  fallbackFormula?: string;
  ariaLabel?: string;
  displayMode?: boolean;
}

const SYMBOL_REPLACEMENTS: Array<[RegExp, string]> = [
  [/\\left\[/g, '['],
  [/\\right\]/g, ']'],
  [/\\left\|/g, '|'],
  [/\\right\|/g, '|'],
  [/\\left\(/g, '('],
  [/\\right\)/g, ')'],
  [/\\mathbb\{I\}/g, '𝕀'],
  [/\\mathcal\{C\}/g, '𝒞'],
  [/\\mathcal\{D\}/g, '𝒟'],
  [/\\bar\{\\Delta\}/g, 'Δ̄'],
  [/\\bar\{P\}/g, 'P̄'],
  [/\\bar\{X\}/g, 'X̄'],
  [/\\hat\{y\}/g, 'ŷ'],
  [/\\hat\{v\}/g, 'v̂'],
  [/\\text\{([^}]*)\}/g, '$1'],
  [/\\Delta(?![a-zA-Z])/g, 'Δ'],
  [/\\kappa(?![a-zA-Z])/g, 'κ'],
  [/\\sigma(?![a-zA-Z])/g, 'σ'],
  [/\\cap(?![a-zA-Z])/g, '∩'],
  [/\\cup(?![a-zA-Z])/g, '∪'],
  [/\\in(?![a-zA-Z])/g, '∈'],
  [/\\times(?![a-zA-Z])/g, '×'],
  [/\\cdot(?![a-zA-Z])/g, '·'],
  [/\\approx(?![a-zA-Z])/g, '≈'],
  [/\\le(?![a-zA-Z])/g, '≤'],
  [/\\ge(?![a-zA-Z])/g, '≥'],
  [/\\lfloor(?![a-zA-Z])/g, '⌊'],
  [/\\rfloor(?![a-zA-Z])/g, '⌋'],
  [/\\;/g, ' '],
  [/\\,/g, ' '],
  [/\\!/g, ''],
  [/\\_/g, '_'],
  [/\\max(?![a-zA-Z])/g, 'max'],
  [/\\min(?![a-zA-Z])/g, 'min'],
  [/\\log_2(?![a-zA-Z])/g, 'log₂'],
  [/\\sum(?![a-zA-Z])/g, '∑'],
];

function cleanTexExpr(raw: string): string {
  let out = raw.trim();
  for (const [pat, rep] of SYMBOL_REPLACEMENTS) {
    out = out.replace(pat, rep);
  }
  return out;
}

function readBracedGroup(src: string, startIdx: number): [string, number] {
  if (src[startIdx] !== '{') {
    return [src[startIdx] || '', startIdx + 1];
  }
  let depth = 0;
  let i = startIdx;
  while (i < src.length) {
    if (src[i] === '{' && src[i - 1] !== '\\') depth++;
    else if (src[i] === '}' && src[i - 1] !== '\\') {
      depth--;
      if (depth === 0) {
        return [src.slice(startIdx + 1, i), i + 1];
      }
    }
    i++;
  }
  return [src.slice(startIdx + 1), src.length];
}

function renderTexNodes(expr: string, keyPrefix: string = 'm'): React.ReactNode[] {
  const nodes: React.ReactNode[] = [];
  let i = 0;
  let buf = '';
  let k = 0;

  const flushBuf = () => {
    if (buf) {
      nodes.push(<span key={`${keyPrefix}-t-${k++}`}>{cleanTexExpr(buf)}</span>);
      buf = '';
    }
  };

  while (i < expr.length) {
    if (expr.startsWith('\\frac{', i)) {
      flushBuf();
      const [num, afterNum] = readBracedGroup(expr, i + 5);
      const [den, afterDen] = readBracedGroup(expr, afterNum);
      nodes.push(
        <span
          key={`${keyPrefix}-f-${k++}`}
          style={{
            display: 'inline-flex',
            flexDirection: 'column',
            alignItems: 'center',
            verticalAlign: 'middle',
            margin: '0 0.28em',
            lineHeight: 1.18,
          }}
        >
          <span style={{ borderBottom: '1.5px solid currentColor', padding: '0 0.3em 2px', fontSize: '0.9em' }}>
            {renderTexNodes(num, `${keyPrefix}-fn-${k}`)}
          </span>
          <span style={{ padding: '2px 0.3em 0', fontSize: '0.9em' }}>
            {renderTexNodes(den, `${keyPrefix}-fd-${k}`)}
          </span>
        </span>
      );
      i = afterDen;
      continue;
    }

    if (expr.startsWith('\\binom{', i)) {
      flushBuf();
      const [top, afterTop] = readBracedGroup(expr, i + 6);
      const [bot, afterBot] = readBracedGroup(expr, afterTop);
      nodes.push(
        <span key={`${keyPrefix}-b-${k++}`} style={{ display: 'inline-flex', alignItems: 'center', margin: '0 0.2em' }}>
          <span style={{ fontSize: '1.4em', fontWeight: 300 }}>(</span>
          <span style={{ display: 'inline-flex', flexDirection: 'column', alignItems: 'center', fontSize: '0.82em', lineHeight: 1.1, padding: '0 0.15em' }}>
            <span>{renderTexNodes(top, `${keyPrefix}-bt-${k}`)}</span>
            <span>{renderTexNodes(bot, `${keyPrefix}-bb-${k}`)}</span>
          </span>
          <span style={{ fontSize: '1.4em', fontWeight: 300 }}>)</span>
        </span>
      );
      i = afterBot;
      continue;
    }

    if (expr.startsWith('\\sum_{', i)) {
      flushBuf();
      const [sub, afterSub] = readBracedGroup(expr, i + 5);
      let sup = '';
      let nextIdx = afterSub;
      if (expr.startsWith('^{', afterSub)) {
        [sup, nextIdx] = readBracedGroup(expr, afterSub + 1);
      }
      nodes.push(
        <span
          key={`${keyPrefix}-s-${k++}`}
          style={{
            display: 'inline-flex',
            flexDirection: 'column',
            alignItems: 'center',
            verticalAlign: 'middle',
            margin: '0 0.22em',
            lineHeight: 1.05,
          }}
        >
          {sup && <span style={{ fontSize: '0.68em', opacity: 0.9 }}>{cleanTexExpr(sup)}</span>}
          <span style={{ fontSize: '1.35em', fontWeight: 400 }}>∑</span>
          <span style={{ fontSize: '0.68em', opacity: 0.9 }}>{cleanTexExpr(sub)}</span>
        </span>
      );
      i = nextIdx;
      continue;
    }

    if ((expr[i] === '_' || expr[i] === '^') && expr[i - 1] !== '\\') {
      if (expr[i + 1] === '{') {
        flushBuf();
        const isSub = expr[i] === '_';
        const [inner, afterInner] = readBracedGroup(expr, i + 1);
        const Tag = isSub ? 'sub' : 'sup';
        nodes.push(
          <Tag key={`${keyPrefix}-sc-${k++}`} style={{ fontSize: '0.72em', lineHeight: 0, paddingLeft: '0.06em' }}>
            {renderTexNodes(inner, `${keyPrefix}-si-${k}`)}
          </Tag>
        );
        i = afterInner;
        continue;
      } else if (expr[i + 1] && /[A-Za-z0-9]/.test(expr[i + 1])) {
        flushBuf();
        const isSub = expr[i] === '_';
        const Tag = isSub ? 'sub' : 'sup';
        nodes.push(
          <Tag key={`${keyPrefix}-sc-${k++}`} style={{ fontSize: '0.72em', lineHeight: 0, paddingLeft: '0.04em' }}>
            {expr[i + 1]}
          </Tag>
        );
        i += 2;
        continue;
      }
    }

    buf += expr[i];
    i++;
  }
  flushBuf();
  return nodes;
}

export const MathFormula: React.FC<MathFormulaProps> = ({
  latex,
  fallbackFormula,
  ariaLabel,
  displayMode = true,
}) => {
  const source = (latex || fallbackFormula || '').trim();
  if (!source) return null;

  return (
    <div
      role="math"
      aria-label={ariaLabel || fallbackFormula || source}
      style={{
        display: displayMode ? 'flex' : 'inline-flex',
        justifyContent: displayMode ? 'center' : 'flex-start',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: '0.25rem',
        padding: displayMode ? '1rem 1.25rem' : '0.2rem 0.4rem',
        background: displayMode ? 'rgba(15, 23, 42, 0.85)' : 'transparent',
        border: displayMode ? '1px solid rgba(56, 189, 248, 0.25)' : 'none',
        borderRadius: displayMode ? '0.6rem' : undefined,
        fontFamily: 'Georgia, "Cambria Math", "Times New Roman", serif',
        fontSize: displayMode ? '1.12rem' : '0.95rem',
        color: '#f8fafc',
        overflowX: 'auto',
        maxWidth: '100%',
      }}
    >
      {renderTexNodes(source)}
    </div>
  );
};
