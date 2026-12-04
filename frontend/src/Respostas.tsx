import type { Evento } from "./eventos";
import { terminou, textoEtapa } from "./api";

/** Frases verificadas (sempre com o trecho literal da fonte), avisos, erros e etapa atual. */
export function Respostas({ eventos }: { eventos: Evento[] }) {
  return (
    <div className="answer" aria-busy={!terminou(eventos)}>
      {eventos.map((ev, i) =>
        ev.tipo === "frase" ? (
          <div key={i} className="answer-sentence">
            <p>{ev.texto}</p>
            <details>
              <summary>Fonte: {ev.fonte}</summary>
              <blockquote>{ev.trecho_texto}</blockquote>
            </details>
          </div>
        ) : ev.tipo === "aviso" ? (
          <p key={i} className="answer-warning" role="status">{ev.texto}</p>
        ) : ev.tipo === "erro" ? (
          <p key={i} className="answer-error" role="alert">{ev.mensagem} {ev.o_que_fazer}</p>
        ) : null,
      )}
      {!terminou(eventos) && <p className="answer-step" role="status">{textoEtapa(eventos)}…</p>}
    </div>
  );
}
