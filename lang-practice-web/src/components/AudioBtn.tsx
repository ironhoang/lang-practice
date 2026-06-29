interface Props {
  url: string | null | undefined
  playing: string | null
  onPlay: (url: string) => void
  size?: 'sm' | 'md'
}

export default function AudioBtn({ url, playing, onPlay, size = 'md' }: Props) {
  if (!url) return null
  const isPlaying = playing === url
  return (
    <button
      className={`audio-play-btn ${size} ${isPlaying ? 'active' : ''}`}
      onClick={(e) => { e.stopPropagation(); onPlay(url) }}
      title={isPlaying ? 'Đang phát...' : 'Nghe phát âm'}
    >
      {isPlaying ? '🔊' : '🔈'}
    </button>
  )
}
