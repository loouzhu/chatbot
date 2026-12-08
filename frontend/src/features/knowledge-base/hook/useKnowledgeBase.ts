import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { knowledgeBaseAPi } from "../api/knowledgeBaseApi";

const allFilesQueryKey = ["knowledgeBaseFiles"] as const;

export const useGetAllFiles = () => {
  return useQuery({
    queryKey: allFilesQueryKey,
    gcTime: 0,
    refetchOnMount: "always",
    queryFn: ({ signal }) => knowledgeBaseAPi.getAllFiles(signal),
  });
};

// 上传文件
export const useUploadFile = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (file: File) => knowledgeBaseAPi.uploadFile(file),
    onSuccess: async () => {
      const filters = { queryKey: allFilesQueryKey, exact: true };
      await queryClient.cancelQueries(filters);
      await queryClient.invalidateQueries(filters);
    },
  });
};
