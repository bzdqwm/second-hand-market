package com.yjx.market.service.ai;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.yjx.market.ai.AiGuideClient;
import com.yjx.market.common.oss.ItemCoverResolver;
import com.yjx.market.mapper.ItemMapper;
import com.yjx.market.pojo.entity.Item;
import com.yjx.market.pojo.vo.GuideItemVO;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;

/**
 * 智能找货的编排层（Step 19）。
 * <p>
 * 职责就一件事：<b>把 Python 的「item_id」变成前端能渲染的「商品卡片」</b>。
 * <p>
 * 为什么这层必须存在：
 * <ul>
 *   <li>Python 不碰业务库，只能返回 id + 判定说明；</li>
 *   <li>标题、价格、封面、卖家 id 都在 MySQL，只能 Java 查；</li>
 *   <li>而且要在 <b>流式过程中</b> 完成——用户已经在看推荐文案了，
 *       卡片不能等整段文字生成完才出现。</li>
 * </ul>
 * 所以做法是：Python 每来一帧就立刻透传给前端（不等），
 * 同时偷偷把 {@code stage=result} 那一帧里的 item_ids 记下来；
 * 流结束后立刻回查 MySQL 补详情，再发一帧 {@code stage=items}。
 */
@Slf4j
@Service
public class AiGuideService {

    private final AiGuideClient aiGuideClient;
    private final ItemMapper itemMapper;
    private final ItemCoverResolver coverResolver;
    private final ObjectMapper objectMapper;

    public AiGuideService(AiGuideClient aiGuideClient,
                          ItemMapper itemMapper,
                          ItemCoverResolver coverResolver,
                          ObjectMapper objectMapper) {
        this.aiGuideClient = aiGuideClient;
        this.itemMapper = itemMapper;
        this.coverResolver = coverResolver;
        this.objectMapper = objectMapper;
    }

    /**
     * 跑一次找货。
     *
     * @param onFrame 每收到 Python 的一帧就回调一次（由 Controller 推给前端）
     * @return 流结束后补齐详情的商品卡片
     */
    public GuideOutcome stream(String query, java.util.function.Consumer<String> onFrame) {
        List<Long> itemIds = new ArrayList<>();
        // 用 AtomicReference 而不是普通局部变量：这些值是在 lambda 回调里被赋值的，
        // Java 的 lambda 只能捕获 final / 等效 final 的局部变量。
        java.util.concurrent.atomic.AtomicReference<String> degraded = new java.util.concurrent.atomic.AtomicReference<>("");
        java.util.concurrent.atomic.AtomicReference<String> notice = new java.util.concurrent.atomic.AtomicReference<>("");
        java.util.concurrent.atomic.AtomicReference<List<Map<String, Object>>> tiers =
                new java.util.concurrent.atomic.AtomicReference<>(Collections.emptyList());
        // item_id → Python 给的判定说明（「已确认符合」「⚠️ 描述未提及」等）。
        // 前端直接展示这句话，不该自己编——判定依据在 Python 那边。
        java.util.Map<Long, String> notes = new java.util.HashMap<>();

        aiGuideClient.stream(query, frame -> {
            // ① 先原样透传，绝不能让解析拖慢前端出字
            onFrame.accept(frame);

            // ② 再顺手解析。只关心 result 那一帧
            //
            // 注意这里不能写 frame.contains("\"stage\":\"result\"")：
            // Python 的 json.dumps 默认分隔符是 ", " 和 ": "，实际发出来是
            // {"stage": "result", ...} —— 带空格，精确字符串匹配永远不中。
            // （踩过一次：item_ids 拿到了，但商品卡片一直是空数组。）
            // 所以先用宽松的关键字粗筛，再用 Jackson 精确判断。
            if (frame.contains("result")) {
                try {
                    JsonNode root = objectMapper.readTree(frame);
                    if (!"result".equals(root.path("stage").asText())) {
                        return;
                    }
                    JsonNode data = root.path("data");

                    JsonNode ids = data.path("item_ids");
                    if (ids.isArray()) {
                        for (JsonNode id : ids) {
                            if (id.canConvertToLong()) {
                                itemIds.add(id.asLong());
                            }
                        }
                    }

                    // item_notes 是 { "8": "已确认符合", "9": "⚠️ 描述未提及" }。
                    // key 是字符串（JSON 对象的键只能是字符串），这里转回 Long
                    JsonNode noteNode = data.path("item_notes");
                    if (noteNode.isObject()) {
                        noteNode.properties().forEach(e -> {
                            try {
                                notes.put(Long.parseLong(e.getKey()), e.getValue().asText(""));
                            } catch (NumberFormatException ignored) {
                                // 不是数字的键直接忽略，不影响别的
                            }
                        });
                    }

                    degraded.set(data.path("degraded").asText(""));
                    notice.set(data.path("notice").asText(""));

                    JsonNode tierNode = data.path("tiers");
                    if (tierNode.isArray()) {
                        tiers.set(objectMapper.convertValue(
                                tierNode,
                                objectMapper.getTypeFactory()
                                        .constructCollectionType(List.class, Map.class)));
                    }
                } catch (Exception e) {
                    // 解析失败不影响主流程：前端照样拿到字符串帧自己解析
                    log.warn("找货 result 帧解析失败，跳过补详情：err={}", e.getMessage());
                }
            }
        });

        // ③ 补齐商品详情
        List<GuideItemVO> items = loadItems(itemIds, notes);
        return new GuideOutcome(items, tiers.get(), degraded.get(), notice.get());
    }

    /**
     * 按 id 批量查商品，保持 Python 给的顺序。
     * <p>
     * 为什么不能直接用 selectBatchIds 的返回顺序：它按主键排，
     * 而 Python 的顺序是「确认符合的在前、相似度高的在前」——那是推荐顺序，不能乱。
     */
    private List<GuideItemVO> loadItems(List<Long> ids, java.util.Map<Long, String> notes) {
        if (ids == null || ids.isEmpty()) {
            return Collections.emptyList();
        }

        List<Item> rows;
        try {
            rows = itemMapper.selectBatchIds(ids);
        } catch (Exception e) {
            // 查详情失败不该让整次找货失败：文案已经给出去了，
            // 大不了这次没有卡片
            log.warn("找货补详情失败：ids={}, err={}", ids, e.getMessage());
            return Collections.emptyList();
        }

        java.util.Map<Long, Item> byId = new java.util.HashMap<>();
        for (Item it : rows) {
            byId.put(it.getId(), it);
        }

        List<GuideItemVO> out = new ArrayList<>(ids.size());
        for (Long id : ids) {
            Item it = byId.get(id);
            if (it == null) {
                // 查不到说明商品被删了，跳过而不是塞个空卡片
                continue;
            }
            GuideItemVO vo = new GuideItemVO();
            vo.setId(it.getId());
            vo.setTitle(it.getTitle());
            vo.setPrice(it.getPrice());
            // 【必须走签名】item.cover_url 存的是 OSS object key（items/2026/…/x.jpg），
            // 不是能直接塞进 <img src> 的地址。私有桶必须签名才可访问，
            // 直接把 key 给前端，浏览器会当成相对路径去请求当前域名 → 404 → 破图。
            // 踩过一次：找货卡片全是裂图，列表页却是好的（因为列表走了 resolver）。
            vo.setCoverUrl(coverResolver.thumbUrl(it.getCoverUrl()));
            vo.setStatus(it.getStatus());
            vo.setSellerId(it.getSellerId());
            vo.setMatchNote(notes == null ? null : notes.get(id));
            out.add(vo);
        }
        return out;
    }

    /**
     * 一次找货的产出。
     *
     * @param items    补好详情的商品卡片
     * @param tiers    价位分档信息（Python 算的，Java 只透传）
     * @param degraded "" 正常 / "L1" 联网不可用
     * @param notice   给用户的提示（如「平台暂时没有在售」）
     */
    public record GuideOutcome(List<GuideItemVO> items,
                               List<Map<String, Object>> tiers,
                               String degraded,
                               String notice) {
    }
}
