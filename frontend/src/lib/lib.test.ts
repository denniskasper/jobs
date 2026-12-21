import { expect, test } from 'vitest'

import { bookmarkButton } from './bookmark'
import { fileOf, inFolder } from './folder'
import { NOTHING_SAID, cite, parts, uncite, written } from './quote'
import { textIn } from './search'
import { capitalised, counted, day, kilobytes, minute } from './words'

test('a message is sent as what it says, with each passage quoted line by line above it', () => {
  const draft = cite({ opening: 'Shorter. ', passages: [] }, ' One line.\r\n\r\n  Another. ')
  draft.passages[0]!.said = 'Join these.\n'

  expect(written(cite(draft, 'x'))).toBe(
    'Shorter.\n\n> One line.\n>\n> Another.\n\nJoin these.\n\n> x',
  )
  expect(written(cite(NOTHING_SAID, 'x'))).toBe('> x')
})

test('a passage taken out leaves what was said about it', () => {
  const draft = {
    opening: null,
    passages: [
      { passage: 'one', said: 'First.' },
      { passage: 'two', said: 'Second.' },
    ],
  }

  expect(written(uncite(draft, 1))).toBe('> one\n\nFirst.\n\nSecond.')
  expect(written(uncite(draft, 0))).toBe('First.\n\n> two\n\nSecond.')
  expect(uncite(cite(NOTHING_SAID, 'x'), 0)).toEqual(NOTHING_SAID)
})

test('a message that was sent is told apart into what it quotes and what it says', () => {
  expect(parts('Shorter.\n\n> One line.\n>\n> Another.\n\nJoin these.\n\nPlease.')).toEqual([
    { quote: false, text: 'Shorter.' },
    { quote: true, text: 'One line.\n\nAnother.' },
    { quote: false, text: 'Join these.\n\nPlease.' },
  ])
})

test('the bookmark button is one line, and survives the decoding a browser does', () => {
  const target = 'https://jobs.example.org/applications/new?100%25'
  const button = bookmarkButton(target)

  expect(button).toMatch(/^javascript:\(function\(\)/)
  expect(button).not.toContain('\n')
  expect(decodeURIComponent(button)).toContain(JSON.stringify(target))
})

test('an address gives up only the fields asked for, as the text they are', () => {
  expect(textIn('link', 'text')({ link: '4711', other: 'x' })).toEqual({ link: '4711' })
})

test('an Application is addressed by its folder', () => {
  expect(inFolder('anker/2026-09-02-architect')).toEqual({
    company: 'anker',
    name: '2026-09-02-architect',
  })
  expect(fileOf('anker/2026-09-02-architect', 'sent', 1, 'My letter?.pdf')).toBe(
    '/api/applications/anker/2026-09-02-architect/sent/1/My%20letter%3F.pdf',
  )
})

test('moments, sizes and counts are put in words', () => {
  expect(day('2026-09-18T09:30:00Z')).toBe('2026-09-18')
  expect(minute('2026-09-18T09:30:00Z')).toBe('2026-09-18 09:30')
  expect(kilobytes(2150)).toBe('2.1 KB')
  expect(counted(1, 'hop', 'hops')).toBe('1 hop')
  expect(counted(0, 'hop', 'hops')).toBe('0 hops')
  expect(capitalised('waiting')).toBe('Waiting')
})
