import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { HALF_HOURS } from "@/lib/time-of-day"

/** Dropdown of half-hour `HH:MM` times from 00:00 to 24:00 (`HALF_HOURS`), used by the admin venue opening-hours and price-rule editors.
 * `label` becomes the trigger's aria-label since the select has no visible label of its own. */
function TimeOfDaySelect({
  value,
  onValueChange,
  label,
  className,
  disabled,
}: {
  value: string
  onValueChange: (value: string) => void
  label: string
  className?: string
  disabled?: boolean
}) {
  return (
    <Select value={value} onValueChange={onValueChange} disabled={disabled}>
      <SelectTrigger aria-label={label} className={className ?? "w-[6.5rem] font-mono tabular"}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent className="max-h-72">
        {HALF_HOURS.map((time) => (
          <SelectItem key={time} value={time} className="font-mono tabular">
            {time}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}

export { TimeOfDaySelect }
