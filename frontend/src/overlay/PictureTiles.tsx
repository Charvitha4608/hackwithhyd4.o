/**
 * Picture tiles: what she can pick when speech failed or was not understood (the last rung of
 * the intent ladder). Photo + task icon; each tile is sahay.tile.<id>, 160 px.
 *
 * With "Small names" on, a tile also carries the person's name and what the tile does, each
 * taken straight from the dictionary (src/i18n.tsx) and stacked on its own line, so no Telugu
 * phrase is composed here. The photo, the task badge and the tap target are unchanged, so a
 * non-reader still picks by face and icon.
 */
import { CrossIcon, HouseIcon } from '../icons'
import { SmallName, personName, useSmallNames, type NameKey } from '../i18n'
import { PersonPhoto } from '../phone/Tap'
import { useController, useSahay } from '../session/hooks'
import { TILES } from '../session/match'
import { TaskBadge } from './PlaceIcon'

/** The dictionary entry that names what a tile does. */
const TASK_NAME: Record<string, NameKey> = {
  video_call: 'phone.video',
  send_money: 'bank.send',
  im_lost: 'dock.take_me_back',
}

export function PictureTiles() {
  const c = useController()
  const open = useSahay((s) => s.tiles)
  const { on, lang } = useSmallNames()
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
        {TILES.map((t) => {
          const photo = on ? 96 : 112
          return (
            <button
              key={t.id}
              type="button"
              data-sid={`sahay.tile.${t.id}`}
              aria-label={t.id.replace(/_/g, ' ')}
              onClick={() => c.chooseTile(t.id)}
              className="sahay-overlay-btn relative flex h-[160px] flex-col items-center justify-center gap-1 rounded-3xl bg-sky-50 shadow-sm ring-2 ring-sky-200"
            >
              {t.contact_id ? (
                <PersonPhoto id={t.contact_id} size={photo} />
              ) : (
                <span
                  className="flex items-center justify-center rounded-full bg-slate-200 text-slate-700"
                  style={{ width: photo, height: photo }}
                >
                  <HouseIcon size={photo * 0.62} />
                </span>
              )}
              {on ? (
                <span className="flex flex-col items-center leading-tight">
                  <SmallName text={personName(t.contact_id, lang)} place="inline" />
                  <SmallName k={TASK_NAME[t.task]} place="inline" size="sm" tone="muted" />
                </span>
              ) : null}
              <span className="absolute right-3 bottom-3">
                <TaskBadge task={t.task} size={52} />
              </span>
            </button>
          )
        })}
      </div>
    </div>
  )
}

export default PictureTiles
