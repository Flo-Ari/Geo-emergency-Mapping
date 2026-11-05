const METERS_PER_CSS_PIXEL = .0254 / 96
/** A representative screen scale, using the conventional 96 CSS pixels per inch. */
export function scaleDenominator(metersPerPixel: number) { return Math.max(1, Math.round(metersPerPixel / METERS_PER_CSS_PIXEL)) }
export function scaleText(denominator: number) { return `1:${Math.round(denominator).toLocaleString('en-US')}` }
