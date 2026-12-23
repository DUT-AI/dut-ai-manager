import React from 'react';
import { Empty, Image } from 'antd';

interface DutyEvidenceSectionProps {
  evidenceImages: string[];
}

export const DutyEvidenceSection: React.FC<DutyEvidenceSectionProps> = ({
  evidenceImages,
}) => (
  <div className="flex flex-col h-full">
    <div className="font-semibold text-gray-800 text-xs mb-2 flex justify-between items-center">
      <span>📸 Ảnh chụp thành phẩm ({evidenceImages.length} ảnh):</span>
      <span className="text-[11px] text-gray-400">Nhấp vào ảnh để phóng to</span>
    </div>

    <div className="p-2.5 bg-gray-50/80 rounded-xl border border-gray-200 flex-1 min-h-[300px] overflow-y-auto">
      {evidenceImages.length > 0 ? (
        <Image.PreviewGroup>
          <div className="grid grid-cols-2 gap-2.5">
            {evidenceImages.map((url, idx) => (
              <div key={idx} className="relative group overflow-hidden rounded-lg border border-gray-200 bg-white">
                <Image
                  src={url}
                  className="object-cover h-36 w-full transition-transform duration-200 group-hover:scale-105"
                  alt={`Minh chứng ${idx + 1}`}
                />
                <div className="text-center py-1 text-[11px] text-gray-500 font-medium bg-white/90">
                  Ảnh {idx + 1}
                </div>
              </div>
            ))}
          </div>
        </Image.PreviewGroup>
      ) : (
        <div className="py-16 text-center">
          <Empty description="Chưa có ảnh minh chứng nào được tải lên" />
        </div>
      )}
    </div>
  </div>
);
