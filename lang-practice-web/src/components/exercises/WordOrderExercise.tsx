import { useState, useEffect } from 'react'
import { type Chip, type Exercise, checkAnswer } from '../../lib/lession'
import { useAudio } from '../../hooks/useAudio'
import AudioBtn from '../AudioBtn'

interface Props {
  exercise: Exercise
  onComplete: (correct: boolean) => void
}

export default function WordOrderExercise({ exercise, onComplete }: Props) {
  const { play, playing } = useAudio()
  const [placed, setPlaced]       = useState<Chip[]>([])
  const [remaining, setRemaining] = useState<Chip[]>([...exercise.chips])
  const [shake, setShake]         = useState(false)
  const [attempts, setAttempts]   = useState(0)

  // Reset when exercise changes
  useEffect(() => {
    setPlaced([])
    setRemaining([...exercise.chips])
    setShake(false)
    setAttempts(0)
  }, [exercise.uid])

  const tapRemaining = (chip: Chip) => {
    setRemaining(prev => prev.filter(c => c.id !== chip.id))
    setPlaced(prev => [...prev, chip])
  }

  const tapPlaced = (chip: Chip) => {
    setPlaced(prev => prev.filter(c => c.id !== chip.id))
    // restore to original position in remaining
    setRemaining(prev => {
      const next = [...prev, chip]
      next.sort((a, b) => a.id - b.id)
      return next
    })
  }

  // Auto-check when all chips placed
  useEffect(() => {
    if (placed.length === 0 || placed.length !== exercise.answer.length) return
    if (remaining.length !== 0) return

    const correct = checkAnswer(placed, exercise.answer)
    setAttempts(a => a + 1)

    if (correct) {
      setTimeout(() => onComplete(attempts === 0), 400)
    } else {
      setShake(true)
      setTimeout(() => setShake(false), 500)
    }
  }, [placed, remaining])

  const allPlaced = placed.length === exercise.answer.length

  return (
    <div className="exercise">
      <p className="exercise-label">Sắp xếp theo thứ tự đúng</p>

      <div className="exercise-hint-row">
        {exercise.translation && (
          <p className="exercise-hint">{exercise.translation}</p>
        )}
        <AudioBtn url={exercise.audioUrl} playing={playing} onPlay={play} />
      </div>

      {/* Answer zone */}
      <div className={`answer-zone ${allPlaced ? (checkAnswer(placed, exercise.answer) ? 'correct' : 'wrong') : ''} ${shake ? 'shake' : ''}`}>
        {placed.length === 0 ? (
          <span className="answer-placeholder">Bấm từ bên dưới để xếp...</span>
        ) : (
          placed.map(chip => (
            <button key={chip.id} className="chip placed" onClick={() => tapPlaced(chip)}>
              {chip.text}
            </button>
          ))
        )}
      </div>

      {/* Remaining chips */}
      <div className="chip-pool">
        {remaining.map(chip => (
          <button key={chip.id} className="chip" onClick={() => tapRemaining(chip)}>
            {chip.text}
          </button>
        ))}
      </div>

      {allPlaced && !checkAnswer(placed, exercise.answer) && !shake && (
        <p className="exercise-error">Chưa đúng, hãy thử lại</p>
      )}

      {attempts > 0 && (
        <button className="skip-btn" onClick={() => onComplete(false)}>
          Bỏ qua →
        </button>
      )}
    </div>
  )
}
