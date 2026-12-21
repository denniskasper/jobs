/** An Application is addressed by its folder: its company's, and its own in that one. */
export function inFolder(folder: string): { company: string; name: string } {
  const [company = '', name = ''] = folder.split('/')
  return { company, name }
}

/** Where a file of an Application is served, for a link or a frame. */
export function fileOf(folder: string, ...path: (string | number)[]): string {
  return ['/api/applications', folder, ...path.map(encodeURIComponent)].join('/')
}
