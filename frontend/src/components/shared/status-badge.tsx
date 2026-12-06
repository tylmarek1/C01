import { Badge } from "@/components/ui/badge"
import { PAYMENT_STATUS_VARIANT, usePaymentStatusLabels } from "@/lib/payment-status"
import { STATUS_VARIANT, useStatusLabels } from "@/lib/reservation-status"
import type { PaymentStatus, ReservationStatus } from "@/types"

/** Badge for a reservation status — translated label, colour from `STATUS_VARIANT`, with a leading dot. */
function StatusBadge({ status, className }: { status: ReservationStatus; className?: string }) {
  const labels = useStatusLabels()
  return (
    <Badge variant={STATUS_VARIANT[status]} dot className={className}>
      {labels[status]}
    </Badge>
  )
}

/** Badge for a reservation's payment status — translated label, colour from `PAYMENT_STATUS_VARIANT`. */
function PaymentBadge({ status, className }: { status: PaymentStatus; className?: string }) {
  const labels = usePaymentStatusLabels()
  return (
    <Badge variant={PAYMENT_STATUS_VARIANT[status]} className={className}>
      {labels[status]}
    </Badge>
  )
}

export { PaymentBadge, StatusBadge }
