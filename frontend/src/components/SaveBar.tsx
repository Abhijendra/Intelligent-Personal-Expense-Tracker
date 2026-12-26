interface Props {
  label: string
  message: string
  hasChanges: boolean
  saving: boolean
  onDiscard: () => void
  onSave: () => void
}

/** Stays at the bottom of the window: nothing is saved until "Save changes" is pressed. */
export default function SaveBar({ label, message, hasChanges, saving, onDiscard, onSave }: Props) {
  return (
    <div className={`save-bar${hasChanges ? ' has-changes' : ''}`} role="group" aria-label={label}>
      <p aria-live="polite">{message}</p>
      {hasChanges && (
        <button type="button" className="btn btn--quiet" disabled={saving} onClick={onDiscard}>
          Discard
        </button>
      )}
      <button type="button" className="btn btn--primary" disabled={!hasChanges || saving} onClick={onSave}>
        {saving ? 'Saving…' : 'Save changes'}
      </button>
    </div>
  )
}
