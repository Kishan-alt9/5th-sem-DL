import table from "../results/metrics/sensitivity.json" with {type:"json"};
import screening from "../results/metrics/screen.json" with {type:"json"};

export {screening};
export const review = Math.round(screening.advisory.threshold * 1000);
export const strict = Math.round(screening.threshold * 1000);
export const percent = n => n == null ? "—" : (100 * n).toFixed(1) + "%";

export function replay(index) {
  if (!Number.isInteger(index) || index < 0 || index > 1000) throw RangeError("Invalid warning cutoff");
  const positive = table.positive[0], comparison = table.comparison[0];
  const tp = table.positive[index], fp = table.comparison[index];
  const tn = comparison - fp, fn = positive - tp;
  return {tp, fp, tn, fn, positive, comparison, warned: tp + fp, withheld: table.withheld[index],
    recall: tp / positive, falseRate: fp / comparison,
    precision: tp + fp ? tp / (tp + fp) : null, f1: 2 * tp / (2 * tp + fp + fn)};
}

export const points = Array.from({length:1001}, (_, i) => replay(i));
export const matchesReport = [[review, screening.advisory.test], [strict, screening.test_results]]
  .every(([index, expected]) => ["tp", "fp", "tn", "fn"].every(key => points[index][key] === expected[key]));
