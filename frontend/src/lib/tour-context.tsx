import { createContext, useContext } from 'react'

export const TourContext = createContext<{ start: () => void }>({ start: () => undefined })
export const useTour = () => useContext(TourContext)
