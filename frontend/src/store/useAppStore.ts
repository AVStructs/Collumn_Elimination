import { create } from "zustand";
import type { ProblemStatus, SolutionOut } from "../api/client";

interface AppState {
  currentProblem: ProblemStatus | null;
  currentSolution: SolutionOut | null;
  setCurrentProblem: (p: ProblemStatus | null) => void;
  setCurrentSolution: (s: SolutionOut | null) => void;
}

export const useAppStore = create<AppState>((set) => ({
  currentProblem: null,
  currentSolution: null,
  setCurrentProblem: (p) => set({ currentProblem: p }),
  setCurrentSolution: (s) => set({ currentSolution: s }),
}));
