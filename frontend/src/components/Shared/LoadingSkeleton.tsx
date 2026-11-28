type Props = {
  kind: 'table' | 'list' | 'block' | 'form'
  label: string
  columns?: string[]
}

export function LoadingSkeleton({ kind, label, columns = [] }: Props) {
  return <div className={`stage2-skeleton stage2-skeleton-${kind}`} role="status" aria-label={label}>
    <span className="stage2-sr-only">{label}</span>
    {kind === 'table' ? <div className="stage2-table-scroll"><table aria-hidden="true"><thead><tr>{columns.map(column => <th key={column} scope="col">{column}</th>)}</tr></thead><tbody>{Array.from({ length: 4 }, (_, row) => <tr key={row}>{columns.map(column => <td key={column} data-label={column}><span className="stage2-skeleton-line" /></td>)}</tr>)}</tbody></table></div>
      : kind === 'list' ? <div aria-hidden="true">{Array.from({ length: 3 }, (_, row) => <div className="stage2-skeleton-list-row" key={row}><span className="stage2-skeleton-line" /><span className="stage2-skeleton-line" /></div>)}</div>
      : kind === 'form' ? <div className="stage2-skeleton-form" aria-hidden="true">{Array.from({ length: 3 }, (_, row) => <div key={row}><span className="stage2-skeleton-line" /><span className="stage2-skeleton-input" /></div>)}<span className="stage2-skeleton-submit" /></div>
      : <div className="stage2-skeleton-block" aria-hidden="true" />}
  </div>
}
