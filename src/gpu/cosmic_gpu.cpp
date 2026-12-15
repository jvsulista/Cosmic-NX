#include "cosmic_gpu.h"
#include <array>
#include <filesystem>
#include <rex/cvar.h>
#include <rex/filesystem.h>
#include <rex/x360/render_hooks.h>
#include <bit>
#include <map>
#include <vector>
#include <tuple>
#include <set>
#include <rex/graphics/register_file.h>
#include <rex/ui/deko3d/cache_dksh.h>
#include "halo3_traductor.h"
#include <rex/graphics/graphics_system.h>
#include <rex/graphics/command_processor.h>
#include <rex/graphics/pipeline/shader/shader.h>
#include <rex/ui/deko3d/presentador.h>
#include <rex/x360/deko/render.h>
#include <rex/x360/decodificador.h>
#include <rex/logging.h>

// Opt-in, one-frame capture. Never replace the normal presented image.
REXCVAR_DEFINE_INT32(cosmic_capture_frame, 0, "Cosmic",
                    "Request an intermediate-surface dump after this many swaps (0 = disabled)")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

REXCVAR_DEFINE_BOOL(cosmic_boot_gpu_trace, false, "Cosmic",
                   "Trace the first sixteen draw states and eight copy/swap operations without thread sampling")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

namespace cosmic {
namespace g = rex::graphics;
namespace x = rex::x360;
class Processor final : public g::CommandProcessor {
 public:
  Processor(g::GraphicsSystem* gs, rex::system::KernelState* ks, ShaderResolver resolver)
      : CommandProcessor(gs, ks), resolver_(std::move(resolver)) {}
 protected:
  bool SetupContext() override {
    auto* provider = static_cast<rex::deko3d::ProveedorDeko3d*>(graphics_system_->provider());
    if (!provider) return false;
    rex::deko3d::FijarSalCache(halo3::HuellaPreludio());
    renderer_ = std::make_unique<x::RenderDk>(*provider, memory_);
    REXLOG_INFO("Cosmic GPU: native deko3d command processor initialized");
    return true;
  }
  void ShutdownContext() override { renderer_.reset(); translated_.clear(); failed_.clear(); shaders_.clear(); }
  g::Shader* LoadShader(g::xenos::ShaderType type, uint32_t, const uint32_t* raw, uint32_t count) override {
    if (!raw || !count || count > 65535) return nullptr;
    if (type != g::xenos::ShaderType::kVertex && type != g::xenos::ShaderType::kPixel) return nullptr;
    std::vector<uint32_t> key; key.reserve(size_t(count)+1);
    key.push_back(uint32_t(type));
    uint64_t hash = 14695981039346656037ull;
    for (uint32_t i=0; i<count; ++i) {
      const uint32_t word = std::byteswap(raw[i]);
      key.push_back(word); hash = (hash ^ word)*1099511628211ull;
    }
    auto found = shaders_.find(key);
    if (found == shaders_.end()) {
      auto shader = std::make_unique<g::Shader>(type, hash, raw, count);
      found = shaders_.emplace(std::move(key), std::move(shader)).first;
      REXLOG_INFO("Cosmic GPU: guest shader type={} words={} hash={:016X}", uint32_t(type), count, hash);
    }
    if (type == g::xenos::ShaderType::kVertex) ++vs_generation_;
    return found->second.get();
  }
  bool IssueDraw(g::xenos::PrimitiveType, uint32_t, IndexBufferInfo*, bool) override {
    if (!renderer_) return false;
    if (x::EsCopia(register_file_->values)) return IssueCopy();
    auto* vs = active_vertex_shader(); auto* ps = active_pixel_shader();
    if (!vs) return MissingShader();
    const auto program = register_file_->Get<g::reg::SQ_PROGRAM_CNTL>();
    const auto context = register_file_->Get<g::reg::SQ_CONTEXT_MISC>();
    const uint32_t interpolators = program.vs_export_count + 1;
    const uint32_t pixel_position = program.param_gen ? context.param_gen_pos : 0xFF;
    const auto* ve = Resolve(true, vs->ucode_data(), interpolators, 0xFF);
    const auto* pe = ps ? Resolve(false, ps->ucode_data(), interpolators, pixel_position) : nullptr;
    if (!ve || (ps && !pe)) return MissingShader();
    x::PeticionDibujo draw;
    draw.registros = register_file_->values; draw.vs = ve; draw.ps = pe;
    draw.vs_microcodigo = vs->ucode_data();
    draw.generacion_vs = vs_generation_;
    // Conservative generation counts: recompute rather than reuse stale state.
    draw.generacion_constantes_vs = draw.generacion_constantes_ps =
        draw.generacion_fetch = draw.generacion_encuadre = ++draw_generation_;
    const bool trace = REXCVAR_GET(cosmic_boot_gpu_trace) && traced_draws_ < 16;
    const auto sequence = trace ? ++traced_draws_ : 0;
    if (trace) {
      const auto* regs = register_file_->values;
      REXLOG_WARN("Cosmic v044 target: draw={} mode={:08X} surface={:08X} mask={:08X} depth={:08X} color0={:08X} ps_outputs={:02X} ps_present={}",
                  sequence, regs[g::XE_GPU_REG_RB_MODECONTROL], regs[g::XE_GPU_REG_RB_SURFACE_INFO],
                  regs[g::XE_GPU_REG_RB_COLOR_MASK], regs[g::XE_GPU_REG_RB_DEPTHCONTROL],
                  regs[g::XE_GPU_REG_RB_COLOR_INFO], pe ? pe->salidas : 0u, pe != nullptr);
    }
    const bool ok = renderer_->Dibujar(draw);
    if (trace) REXLOG_WARN("Cosmic boot GPU: draw {} return={}", sequence, ok);
    return ok;
  }
  bool IssueCopy() override {
    const bool trace = REXCVAR_GET(cosmic_boot_gpu_trace) && traced_copies_ < 8;
    const auto sequence = trace ? ++traced_copies_ : 0;
    if (trace) REXLOG_WARN("Cosmic boot GPU: copy {} enter", sequence);
    const bool ok = renderer_ && renderer_->Copiar(x::LeerRegistrosCopia(register_file_->values));
    if (trace) REXLOG_WARN("Cosmic boot GPU: copy {} return={}", sequence, ok);
    return ok;
  }
 public:
  void IssueSwap(uint32_t, uint32_t width, uint32_t height) override {
    if (renderer_ && graphics_system_->presenter()) {
      ++swap_count_;
      const int32_t capture_frame = REXCVAR_GET(cosmic_capture_frame);
      if (capture_frame > 0 && swap_count_ == static_cast<uint64_t>(capture_frame)) {
        std::error_code ec;
        std::filesystem::create_directories(rex::filesystem::GetExecutableFolder() / "capturas", ec);
        if (!ec) {
          x::g_volcar_dibujos_captura.store(1, std::memory_order_relaxed);
          REXLOG_WARN("Cosmic GPU: requesting one-frame surface capture after swap {}", swap_count_);
        } else {
          REXLOG_ERROR("Cosmic GPU: capture directory creation failed: {}", ec.message());
        }
      }
      const bool trace = REXCVAR_GET(cosmic_boot_gpu_trace) && swap_count_ <= 8;
      if (trace) REXLOG_WARN("Cosmic boot GPU: swap {} enter", swap_count_);
      const bool presented = renderer_->Presentar(graphics_system_->presenter(), x::LeerTexturaSwap(register_file_->values), width, height);
      if (trace) REXLOG_WARN("Cosmic boot GPU: swap {} return={}", swap_count_, presented);
      if (!presented) {
        if (!reported_swap_) { REXLOG_WARN("Cosmic GPU: no resolved swap texture yet"); reported_swap_=true; }
      }
    }
  }
 private:
  using TranslationKey = std::tuple<bool, uint32_t, uint32_t, std::vector<uint32_t>>;
  const x::EntradaShader* Resolve(bool vertex, std::span<const uint32_t> words,
                                uint32_t interpolators, uint32_t pixel_position) {
    if (resolver_) return resolver_(vertex, words);
    TranslationKey key{vertex, interpolators, pixel_position, {words.begin(), words.end()}};
    if (auto it = translated_.find(key); it != translated_.end()) return it->second.get();
    if (failed_.contains(key)) return nullptr;
    auto entry = std::make_unique<x::EntradaShader>();
    std::string error;
    if (!halo3::TraducirMicrocodigo(vertex, words, interpolators, pixel_position, *entry, error)) {
      REXLOG_ERROR("Cosmic GPU: Xenos translation failed, vertex={} words={} reason={}", vertex, words.size(), error);
      failed_.insert(std::move(key));
      return nullptr;
    }
    entry->numero = static_cast<uint32_t>(translated_.size());
    REXLOG_INFO("Cosmic GPU: translated guest shader {} vertex={} GLSL bytes={}", entry->numero, vertex, entry->glsl.size());
    return translated_.emplace(std::move(key), std::move(entry)).first->second.get();
  }
  bool MissingShader() {
    if (!reported_shader_) { REXLOG_ERROR("Cosmic GPU: untranslated guest shader; draw rejected"); reported_shader_=true; }
    return false;
  }
  ShaderResolver resolver_;
  std::map<TranslationKey, std::unique_ptr<x::EntradaShader>> translated_;
  std::set<TranslationKey> failed_;
  std::unique_ptr<x::RenderDk> renderer_;
  std::map<std::vector<uint32_t>, std::unique_ptr<g::Shader>> shaders_;
  uint64_t vs_generation_=0, draw_generation_=0, swap_count_=0;
  uint32_t traced_draws_=0, traced_copies_=0;
  bool reported_shader_=false, reported_swap_=false;
};
class Graphics final : public g::GraphicsSystem {
 public:
  explicit Graphics(ShaderResolver resolver) : resolver_(std::move(resolver)) {}
  std::string name() const override { return "Cosmic deko3d"; }
 protected:
  void CreateProvider(bool) override { provider_ = rex::deko3d::ProveedorDeko3d::Crear(); }
  std::unique_ptr<g::CommandProcessor> CreateCommandProcessor() override {
    return std::make_unique<Processor>(this, kernel_state(), resolver_);
  }
 private:
  ShaderResolver resolver_;
};
std::unique_ptr<rex::system::IGraphicsSystem> CreateGpu(ShaderResolver resolver) {
  return std::make_unique<Graphics>(std::move(resolver));
}
}
