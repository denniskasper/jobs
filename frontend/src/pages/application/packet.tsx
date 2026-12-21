import { type FormEvent, useState } from 'react'

import { buildPacket, getApplicationQueryKey, markSent } from '../../api/generated'
import { fileOf } from '../../lib/folder'
import { useChange } from '../../lib/query'
import { minute } from '../../lib/words'
import { STATUS } from '../../ui/badge'
import { Button } from '../../ui/button'
import { Choice, Input } from '../../ui/field'
import { Alert, Note, Refused, Status } from '../../ui/note'
import { Part, type PartProps } from './page'

/** The files that go out, once they are built. */
export function Packet({ held, at }: PartProps) {
  const { folder, packet, status, no_packet_printer } = held
  return (
    <Part id="packet" title="Packet">
      {packet.length === 0 ? (
        <Note>No Packet has been built.</Note>
      ) : (
        <>
          <ul>
            {packet.map((name) => (
              <li key={name} className="border-b border-hair py-2 wrap-anywhere">
                <a href={fileOf(folder, 'packet', name)} download>
                  {name}
                </a>
              </li>
            ))}
          </ul>
          {status === 'todo' && <MarkSent held={held} at={at} />}
        </>
      )}
      {no_packet_printer ? (
        <Status>{no_packet_printer}</Status>
      ) : status !== 'todo' ? (
        <Note>This Application is {STATUS[status].label}, so no Packet can be built for it.</Note>
      ) : (
        <Build held={held} at={at} />
      )}
    </Part>
  )
}

function Build({ held: { shapes, default_shape }, at }: PartProps) {
  const [shape, setShape] = useState<string>(default_shape)
  const building = useChange(() => buildPacket(at.company, at.name, { shape }), {
    page: getApplicationQueryKey(at.company, at.name),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    building.mutate()
  }

  return (
    <form onSubmit={submit} className="space-y-3 pt-2">
      <Refused what="Not built." why={building.error} />
      <Choice
        legend="Shape"
        name="shape"
        choices={shapes}
        chosen={shape}
        onChoose={setShape}
        note="The Letter, then its Documents in their order, the resume first. Building again replaces what was built before."
      />
      <Button type="submit" busy={building.isPending && 'Building…'}>
        Build
      </Button>
    </form>
  )
}

function MarkSent({ held: { channels, posting }, at }: PartProps) {
  const [channel, setChannel] = useState<string>(channels[0]?.value ?? '')
  const [where, setWhere] = useState(posting?.url ?? '')
  const marking = useChange(() => markSent(at.company, at.name, { channel, where }), {
    page: getApplicationQueryKey(at.company, at.name),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    marking.mutate()
  }

  return (
    <form onSubmit={submit} className="space-y-4 pt-2">
      <Refused what="Not marked sent." why={marking.error} />
      <Choice
        legend="Sent by"
        name="channel"
        choices={channels}
        chosen={channel}
        onChoose={setChannel}
      />
      <Input
        id="where"
        label="Where it went"
        autoComplete="off"
        value={where}
        onChange={(event) => setWhere(event.target.value)}
        note="The portal's address, or the email address. Once you have sent these files, marking them sent keeps them as they are and sets the Status to Waiting."
      />
      <Button type="submit" busy={marking.isPending && 'Marking…'}>
        Mark sent
      </Button>
    </form>
  )
}

/** What went out, to whom, and when. */
export function Submissions({ held }: PartProps) {
  const { folder, submissions, submissions_problem } = held
  return (
    <Part id="submissions" title="Submissions">
      {submissions_problem && (
        <Alert>
          <strong>Its Submissions could not be read.</strong> {submissions_problem}. Fix
          application.yaml by hand and reload.
        </Alert>
      )}
      {submissions.map((submission, place) => (
        <div key={submission.at}>
          <p className="text-small wrap-anywhere text-ink-2">
            <span className="figures">{minute(submission.at)}</span> by {submission.channel_label} to{' '}
            {submission.where}
          </p>
          <ul>
            {submission.files.map(({ name, sha256 }) => (
              <li key={name} className="border-b border-hair py-2 wrap-anywhere">
                <a href={fileOf(folder, 'sent', place + 1, name)} download>
                  {name}
                </a>
                <span className="figures block text-small text-ink-3" title={`SHA-256 ${sha256}`}>
                  {sha256.slice(0, 12)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </Part>
  )
}
