import { useState, useEffect, useMemo } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getUnit } from '../api/catalog'
import { updateUnitProgress } from '../api/progress'
import { buildLessionQueue } from '../lib/lession'
import WordOrderExercise from '../components/exercises/WordOrderExercise'
import PronunciationExercise from '../components/exercises/PronunciationExercise'

interface Result { uid: string; correct: boolean }

export default function LessionPage() {
  const { unitId } = useParams<{ unitId: string }>()
  const navigate   = useNavigate()

  const { data: unit, isLoading } = useQuery({
    queryKey: ['unit', unitId],
    queryFn: () => getUnit(unitId!).then(r => r.data),
  })

  const queue = useMemo(() => {
    if (!unit) return null
    return buildLessionQueue(unit.phrases)
  }, [unit])

  const [index,   setIndex]   = useState(0)
  const [results, setResults] = useState<Result[]>([])
  const [started, setStarted] = useState(false)

  // Mark in_progress once
  useEffect(() => {
    if (unit && !started) {
      setStarted(true)
      updateUnitProgress(unitId!, 'in_progress').catch(() => {})
    }
  }, [unit])

  if (isLoading) return <div className="page"><p>Đang tải...</p></div>

  if (!unit) return <div className="page"><p>Không tìm thấy bài học</p></div>

  if (queue === null) {
    return (
      <div className="page lession-error">
        <p>Unit chưa đủ nội dung để tạo bài luyện tập</p>
        <p className="lession-error-hint">(Cần ít nhất 2 cụm từ và 4 câu ví dụ)</p>
        <button className="back-btn" onClick={() => navigate(-1)}>← Quay lại</button>
      </div>
    )
  }

  const exercise = queue[index]

  const handleComplete = (correct = true) => {
    setResults(prev => [...prev, { uid: exercise.uid, correct }])
    if (index + 1 >= queue.length) {
      navigate(`/lession/${unitId}/done`, {
        state: {
          unitTitle: unit.title,
          total:     queue.length,
          results:   [...results, { uid: exercise.uid, correct }],
        },
        replace: true,
      })
    } else {
      setIndex(i => i + 1)
    }
  }

  const progress = ((index) / queue.length) * 100

  return (
    <div className="lession-page">
      {/* Header */}
      <div className="lession-header">
        <button className="lession-close" onClick={() => navigate(-1)}>✕</button>
        <div className="lession-progress-bar">
          <div className="lession-progress-fill" style={{ width: `${progress}%` }} />
        </div>
        <span className="lession-counter">{index + 1}/{queue.length}</span>
      </div>

      {/* Exercise */}
      <div className="lession-body">
        {exercise.type === 'word_order' && (
          <WordOrderExercise
            key={exercise.uid}
            exercise={exercise}
            onComplete={(correct) => handleComplete(correct)}
          />
        )}
        {exercise.type === 'pronunciation' && (
          <PronunciationExercise
            key={exercise.uid}
            exercise={exercise}
            unitId={unitId!}
            onComplete={() => handleComplete(true)}
          />
        )}
      </div>
    </div>
  )
}
