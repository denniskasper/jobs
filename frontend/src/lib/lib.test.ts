import { expect, test } from 'vitest'

import { bookmarkButton } from './bookmark'
import { fileOf, inFolder } from './folder'
import { cited } from './quote'
import { textIn } from './search'
import { capitalised, counted, day, kilobytes, minute } from './words'

test('a passage is quoted line by line, with room to type under it', () => {
  expect(cited('', ' One line.\r\n\r\n  Another. ')).toBe('> One line.\n>\n> Another.\n\n')
})

test('a passage goes below what the message holds, a blank line apart', () => {
  expect(cited('Shorter', 'x')).toBe('Shorter\n\n> x\n\n')
  expect(cited('Shorter\n', 'x')).toBe('Shorter\n\n> x\n\n')
  expect(cited('Shorter\n\n', 'x')).toBe('Shorter\n\n> x\n\n')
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
