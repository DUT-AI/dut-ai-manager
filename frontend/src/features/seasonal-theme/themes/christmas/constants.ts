/** Internal countdown phase for the Christmas sidebar diorama card. */
export type CountdownPhase =
  | 'countdown'
  | 'christmas_eve'
  | 'christmas_day'
  | 'year_end';

/** Display payload for the Vietnamese Christmas countdown label. */
export interface CountdownDisplay {
  phase: CountdownPhase;
  label: string;
  daysRemaining: number | null;
}

/** Single wish message displayed by the waving snowman companion widget. */
export interface SnowmanWishItem {
  id: string;
  text: string;
}

/** Plain-text festive wishes tailored to DUT AI Club members. */
export const SNOWMAN_WISHES: readonly SnowmanWishItem[] = [
  {
    id: 'wish-clean-build',
    text: 'Chúc team DUT AI mùa Noel chạy code mượt mà, build một lần là xanh!',
  },
  {
    id: 'wish-warm-lab',
    text: 'Giáng sinh ấm áp nhé! Nhớ nghỉ tay uống ly cacao nóng trước khi train model tiếp.',
  },
  {
    id: 'wish-smart-robot',
    text: 'Robot DUT AI gửi bạn thật nhiều năng lượng tích cực cho chặng nước rút cuối năm!',
  },
  {
    id: 'wish-team-spirit',
    text: 'Chúc các thành viên CLB luôn giữ lửa đam mê nghiên cứu AI và gắn kết cùng nhau.',
  },
  {
    id: 'wish-happy-new-year',
    text: 'An lành mùa lễ hội và sẵn sàng bứt phá với thật nhiều ý tưởng mới cùng DUT AI!',
  },
];
