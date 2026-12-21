// Offline candidates only. Keras gate order is input, forget, candidate, output.
import {convolution, hostnameScore} from "../extension/inference.mjs";

const sigmoid = x => 1 / (1 + Math.exp(-x));

function addProduct(out, input, matrix) {
  for (let i = 0; i < input.length; i++) {
    const row = matrix[i], value = input[i];
    for (let j = 0; j < out.length; j++) out[j] += value * row[j];
  }
}

function recurrentMax(sequence, [kernel, recurrent, bias], reverse) {
  const n = recurrent.length;
  const hidden = new Float64Array(n), cell = new Float64Array(n);
  const best = new Array(n).fill(-Infinity);
  for (let t = 0; t < sequence.length; t++) {
    const x = sequence[reverse ? sequence.length - 1 - t : t];
    const gates = bias.slice();
    addProduct(gates, x, kernel);
    addProduct(gates, hidden, recurrent);
    for (let i = 0; i < n; i++) {
      cell[i] = sigmoid(gates[i+n]) * cell[i] + sigmoid(gates[i]) * Math.tanh(gates[i+2*n]);
      hidden[i] = sigmoid(gates[i+3*n]) * Math.tanh(cell[i]);
      best[i] = Math.max(best[i], hidden[i]);
    }
  }
  return best;
}

export function score(host, model) {
  if (model.kind === "cnn") return hostnameScore(host, model.weights);
  if (host.length > 96) throw Error("Recurrent candidate requires a long-host fallback");
  const {embedding, conv, forward, backward, dense} = model.weights;
  let x = Array.from(host.padStart(96, "\0"), c => embedding[c.charCodeAt(0)]);
  if (conv) {
    const rows = convolution(x, conv);
    x = [];
    for (let i = 0; i + 3 < rows.length; i += 4) {
      x.push(rows[i].map((v, j) => Math.max(v, rows[i+1][j], rows[i+2][j], rows[i+3][j])));
    }
  }
  const vector = recurrentMax(x, forward, false).concat(recurrentMax(x, backward, true));
  const output = dense[1].slice();
  addProduct(output, vector, dense[0]);
  return sigmoid(output[0]);
}
