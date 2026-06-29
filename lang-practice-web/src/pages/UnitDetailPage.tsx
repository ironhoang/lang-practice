import { useParams, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getUnit } from '../api/catalog'
import { getUnitProgress } from '../api/progress'
import { useAudio } from '../hooks/useAudio'
import AudioBtn from '../components/AudioBtn'

export default function UnitDetailPage() {
  const { id }   = useParams<{ id: string }>()
  const navigate = useNavigate()
  const { play, playing } = useAudio()

  const { data: unit, isLoading } = useQuery({
    queryKey: ['unit', id],
    queryFn: () => getUnit(id!).then((r) => r.data),
  })

  const { data: progress } = useQuery({
    queryKey: ['progress', id],
    queryFn: () => getUnitProgress(id!).then((r) => r.data),
    retry: false,
  })

  if (isLoading) return <div className="page"><p>Đang tải...</p></div>
  if (!unit)     return <div className="page"><p>Không tìm thấy bài học</p></div>

  const status = progress?.status ?? 'not_started'

  return (
    <div className="page">
      <button className="back-btn" onClick={() => navigate(-1)}>← Quay lại</button>

      <div className="unit-detail-header">
        <h1>{unit.title}</h1>
        <div className="progress-actions">
          {status === 'completed' ? (
            <span className="badge-completed">✅ Đã hoàn thành</span>
          ) : (
            <span className="badge-status">
              {status === 'in_progress' ? '📖 Đang học' : '🔒 Chưa bắt đầu'}
            </span>
          )}
        </div>
      </div>

      <div className="phrase-list">
        {unit.phrases.map((phrase, i) => (
          <div key={phrase.id} className="phrase-card">
            <div className="phrase-header">
              <span className="phrase-num">{i + 1}</span>
              <div style={{ flex: 1 }}>
                <div className="phrase-text-row">
                  <p className="phrase-text">{phrase.text}</p>
                  <AudioBtn url={phrase.audio_url} playing={playing} onPlay={play} />
                </div>
                {phrase.translation && (
                  <p className="phrase-translation">{phrase.translation}</p>
                )}
              </div>
            </div>
            <ul className="example-list">
              {phrase.examples.map((ex) => (
                <li key={ex.id} className="example-item">
                  <span>{ex.text}</span>
                  <AudioBtn url={ex.audio_url} playing={playing} onPlay={play} size="sm" />
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      <div className="unit-footer">
        <button
          className={status === 'completed' ? 'btn-outline' : 'btn-primary'}
          onClick={() => navigate(`/lession/${id}`)}
        >
          {status === 'completed' ? '🔄 Luyện tập lại' : '🚀 Bắt đầu luyện tập'}
        </button>
      </div>
    </div>
  )
}
