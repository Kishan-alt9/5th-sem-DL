// Offline parity check for the retired page experiment.
export function pageScores(page, models) {
  function predict(model, input) {
    if (!model) return {state:"unavailable"};
    if (!input.some(Boolean)) return {state:"no features"};
    let x = input;
    for (const {w,b} of model.layers) {
      const next = b.slice();
      for (let i=0;i<x.length;i++) if (x[i]) {
        for(let j=0;j<next.length;j++) next[j]+=x[i]*w[i][j];
      }
      x = next.length===1 ? next : next.map(n=>Math.max(0,n));
    }
    const score = 1/(1+Math.exp(-x[0]));
    return {score,threshold:model.cutoff,state:score>=model.cutoff?"review":"below cutoff"};
  }
  const words = Array(1024).fill(0);
  for(const i of page.tokens) words[i]=1;
  return {dom_model:predict(models?.dom,page.counts.map(Math.log1p)),
          text_model:predict(models?.text,words)};
}
