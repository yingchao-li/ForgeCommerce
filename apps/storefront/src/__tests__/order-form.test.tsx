import { zodResolver } from "@hookform/resolvers/zod"
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useForm } from "react-hook-form"
import { describe, expect, it, vi } from "vitest"

import { AddressFields, orderFormSchema, toOrderBody, type OrderFormValues } from "@/features/cart/address-fields"

function Harness({ onValid }: { onValid: (v: unknown) => void }) {
  const form = useForm<OrderFormValues>({ resolver: zodResolver(orderFormSchema), defaultValues: { po_reference: "", company: "", street: "", postal_code: "", city: "", country: "" } })
  return (
    <form noValidate onSubmit={form.handleSubmit((v) => onValid(toOrderBody(orderFormSchema.parse(v))))}>
      <AddressFields register={form.register} errors={form.formState.errors} />
      <button type="submit">Place order</button>
    </form>
  )
}

describe("order / address form validation", () => {
  it("blocks submission and announces errors when fields are empty", async () => {
    const onValid = vi.fn()
    render(<Harness onValid={onValid} />)
    await userEvent.click(screen.getByRole("button", { name: "Place order" }))
    expect(await screen.findByText("Enter a street and number")).toBeInTheDocument()
    expect(screen.getByText(/2-letter country code/)).toBeInTheDocument()
    expect(onValid).not.toHaveBeenCalled()
  })
  it("submits a normalised body once valid", async () => {
    const onValid = vi.fn()
    render(<Harness onValid={onValid} />)
    await userEvent.type(screen.getByLabelText("Ship to: company"), "Alpha GmbH")
    await userEvent.type(screen.getByLabelText("Street and number"), "Werkstr. 1")
    await userEvent.type(screen.getByLabelText(/Postal code/i), "90402")
    await userEvent.type(screen.getByLabelText(/City/i), "Nürnberg")
    await userEvent.type(screen.getByLabelText(/Country/i), "de")
    await userEvent.click(screen.getByRole("button", { name: "Place order" }))
    await waitFor(() => expect(onValid).toHaveBeenCalledTimes(1))
    expect(onValid).toHaveBeenCalledWith({ po_reference: null, shipping_address: { company: "Alpha GmbH", street: "Werkstr. 1", postal_code: "90402", city: "Nürnberg", country: "DE" } })
  })
})
