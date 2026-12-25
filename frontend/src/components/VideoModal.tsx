import { useEffect } from 'react'

const VIDEO_URL = 'https://www.youtube.com/embed/dQw4w9WgXcQ?autoplay=1'

export default function VideoModal({ onClose }: { onClose: () => void }) {
  useEffect(() => {
    function handleKey(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleKey)
    return () => document.removeEventListener('keydown', handleKey)
  }, [onClose])

  return (
    <div
      className="modal-overlay is-open"
      role="dialog"
      aria-modal="true"
      aria-label="How Spendly works"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <div className="modal-box">
        <button type="button" className="modal-close" aria-label="Close" onClick={onClose}>
          &times;
        </button>
        <div className="modal-video-wrap">
          <iframe src={VIDEO_URL} title="How Spendly works" allow="autoplay; encrypted-media" allowFullScreen />
        </div>
      </div>
    </div>
  )
}
