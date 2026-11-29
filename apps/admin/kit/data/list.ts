/** A column sort, as the table reports it. The API pages are server-ordered, so tables pass `[]`. */
export interface SortRule {
  id: string
  desc: boolean
}
