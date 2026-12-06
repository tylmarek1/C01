import * as React from "react"
import { Avatar as AvatarPrimitive } from "radix-ui"

import { cn } from "@/lib/utils"

/** Square-cut avatar frame (Radix Avatar root); `size` (`sm`/`default`/`lg`) also scales the fallback initials via `data-size`. */
function Avatar({
  className,
  size = "default",
  ...props
}: React.ComponentProps<typeof AvatarPrimitive.Root> & {
  size?: "default" | "sm" | "lg"
}) {
  return (
    <AvatarPrimitive.Root
      data-slot="avatar"
      data-size={size}
      className={cn(
        "group/avatar relative flex size-9 shrink-0 overflow-hidden rounded-sm select-none data-[size=lg]:size-12 data-[size=sm]:size-7",
        className,
      )}
      {...props}
    />
  )
}

/** The avatar's image; Radix only shows it once it has loaded, otherwise the fallback stays. */
function AvatarImage({ className, ...props }: React.ComponentProps<typeof AvatarPrimitive.Image>) {
  return (
    <AvatarPrimitive.Image
      data-slot="avatar-image"
      className={cn("aspect-square size-full object-cover", className)}
      {...props}
    />
  )
}

/** Initials shown while the image loads or when there is none — uppercase display type sized to the parent avatar. */
function AvatarFallback({ className, ...props }: React.ComponentProps<typeof AvatarPrimitive.Fallback>) {
  return (
    <AvatarPrimitive.Fallback
      data-slot="avatar-fallback"
      className={cn(
        "flex size-full items-center justify-center rounded-sm bg-wash-strong font-display text-[15px] font-extrabold tracking-[0.02em] text-foreground uppercase group-data-[size=sm]/avatar:text-[12px] group-data-[size=lg]/avatar:text-[20px]",
        className,
      )}
      {...props}
    />
  )
}

/** Small status dot pinned to the avatar's bottom-right corner. */
function AvatarBadge({ className, ...props }: React.ComponentProps<"span">) {
  return (
    <span
      data-slot="avatar-badge"
      className={cn(
        "absolute right-0 bottom-0 z-10 inline-flex size-2.5 items-center justify-center rounded-full bg-brand ring-2 ring-card select-none",
        className,
      )}
      {...props}
    />
  )
}

/** Horizontal overlapping stack of avatars, each ringed in the card colour to separate them. */
function AvatarGroup({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="avatar-group"
      className={cn("flex -space-x-2 *:data-[slot=avatar]:ring-2 *:data-[slot=avatar]:ring-card", className)}
      {...props}
    />
  )
}

export { Avatar, AvatarImage, AvatarFallback, AvatarBadge, AvatarGroup }
