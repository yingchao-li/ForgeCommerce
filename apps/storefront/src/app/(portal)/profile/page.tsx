import type { Metadata } from "next"


import { ProfilePage } from "@/features/company/profile-page"

export const metadata: Metadata = { title: "User Profile" }

export default function Page() {
  return <ProfilePage />
}
