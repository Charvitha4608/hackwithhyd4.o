/**
 * Picture tiles: what she can pick when speech failed or was not understood (the last rung of
 * the intent ladder). Photo + task icon, no words; each tile is sahay.tile.<id>, 160 px.
 */
import { CrossIcon, HouseIcon } from '../icons'
import { PersonPhoto } from '../phone/Tap'
import { useController, useSahay } from '../session/hooks'
import { TILES } from '../session/match'
import { TaskBadge } from './PlaceIcon'

export function PictureTiles() {
  const c = useController()
  const open = useSahay((s) => s.tiles)
  if (!open) return null
  return (
    <div className="pointer-events-auto absolute inset-0 z-[50] flex flex-col bg-white/95 px-5 pt-14 pb-20 sahay-fade-in">
      <div className="flex justify-end">
        <button
          type="button"
          data-sid="sahay.tile.close"
          aria-label="Close"
          onClick={() => c.closeTiles()}
          className="sahay-overlay-btn flex h-14 w-14 items-center justify-center rounded-full bg-slate-200 text-slate-600"
        >
          <CrossIcon size={28} />
        </button>
      </div>
      <div className="mt-4 grid flex-1 grid-cols-2 content-center gap-5">
        {TILES.map((t) => (
          <button
            key={t.id}
            type="button"
            data-sid={`sahay.tile.${t.id}`}
            aria-label={t.id.replace(/_/g, ' ')}
            onClick={() => c.chooseTile(t.id)}
            className="sahay-overlay-btn relative flex h-[160px] items-center justify-center rounded-3xl bg-sky-50 shadow-sm ring-2 ring-sky-200"
          >
            {t.contact_id ? (
              <PersonPhoto id={t.contact_id} size={112} />
            ) : (
              <span className="flex h-[112px] w-[112px] items-center justify-center rounded-full bg-slate-200 text-slate-700">
                <HouseIcon size={70} />
              </span>
            )}
            <span className="absolute right-3 bottom-3">
              <TaskBadge task={t.task} size={52} />
            </span>
          </button>
        ))}
      </div>
    </div>
  )
}

export default PictureTiles
