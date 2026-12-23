import { createContext, useContext } from 'react';

export interface CapacityStatus {
  current_count: number;
  incoming_count: number;
  outgoing_count: number;
  future_count: number;
  status: 'safe' | 'warning' | 'overload';
  max_capacity: number;
}

export interface CapacityContextType {
  capacity: CapacityStatus | null;
  capacityStatus: 'safe' | 'warning' | 'overload' | null;
  loading: boolean;
}

export const CapacityContext = createContext<CapacityContextType>({
  capacity: null,
  capacityStatus: null,
  loading: false,
});

export const useCapacity = () => useContext(CapacityContext);
