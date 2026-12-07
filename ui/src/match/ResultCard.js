import "./style.css";
import { formatArmyLead, formatPair } from "./resultFormat";

export default function ResultCard({ result, match, reverse }) {
  if (!result || !result.rows || !result.rows.length) return null;

  const leftPid = reverse ? 2 : 1;
  const left = leftPid === 1 ? match.player1 : match.player2;
  const right = leftPid === 1 ? match.player2 : match.player1;
  const leftName = left && left.bot ? left.bot : "Player " + leftPid;
  const rightName = right && right.bot ? right.bot : "Player " + (leftPid === 1 ? 2 : 1);

  return (
    <div className="result-card">
      <h3>Why this result</h3>
      <p>
        Timings, economy, army, losses, and where those losses happened.
        Each minute is { leftName } – { rightName }. Army lead is { leftName } minus { rightName }.
      </p>
      { result.headline ? <p className="result-headline">{ result.headline }</p> : null }

      <div className="result-scroll">
        <table className="result-table">
          <thead>
            <tr>
              <th></th>
              <th className={ headerClass(result.winner, leftPid) }>{ leftName }</th>
              <th className={ headerClass(result.winner, leftPid === 1 ? 2 : 1) }>{ rightName }</th>
            </tr>
          </thead>
          <tbody>
            { result.rows.map(row => (
              <tr key={ row.id }>
                <th scope="row">{ row.label }</th>
                <td>{ row["p" + leftPid] }</td>
                <td>{ row["p" + (leftPid === 1 ? 2 : 1)] }</td>
              </tr>
            )) }
          </tbody>
        </table>
      </div>

      { result.minutes && result.minutes.length ? (
        <div className="result-scroll">
          <table className="result-table">
            <thead>
              <tr>
                <th>Time</th>
                <th>Workers</th>
                <th>Army value</th>
                <th>Army lead</th>
                <th>Lost</th>
              </tr>
            </thead>
            <tbody>
              { result.minutes.map(minute => {
                const lead = formatArmyLead(minute.army, leftPid);
                return (
                  <tr key={ minute.clock }>
                    <th scope="row">{ minute.clock }</th>
                    <td>{ formatPair(minute.workers, leftPid) }</td>
                    <td>{ formatPair(minute.army, leftPid) }</td>
                    <td className={ "result-lead-" + lead.tone }>{ lead.text }</td>
                    <td>{ formatPair(minute.loss, leftPid) }</td>
                  </tr>
                );
              }) }
            </tbody>
          </table>
        </div>
      ) : null }
    </div>
  );
}

function headerClass(winner, pid) {
  if (winner === pid) return "result-winner";
  if (winner) return "result-loser";
  return undefined;
}
