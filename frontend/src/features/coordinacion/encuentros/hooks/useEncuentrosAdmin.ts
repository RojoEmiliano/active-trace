import { useQuery } from "@tanstack/react-query";
import { getEncuentrosAdmin } from "../services/encuentrosService";

export function useEncuentrosAdmin() {
  return useQuery({
    queryKey: ["encuentros-admin"],
    queryFn: getEncuentrosAdmin,
  });
}
