# routes/routes.py
import pandas as pd
from flask import (
    Blueprint,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from controllers.algoritmaController import (
    engine,
    get_recommendations_by_filters,
    get_similar_tenants,
    get_top_recommendation,
    run_clustering,
)
from controllers.authController import approve_user, login, register
from controllers.dashboardController import (
    get_admin_dashboard,
    get_dashboard_analytics,
    get_superadmin_dashboard,
)
from controllers.datasetController import (
    add_batch_tenants,
    add_tenant,
    delete_batch_tenants,
    delete_tenant,
    download_dataset_csv,
    download_dataset_excel,
    get_all_tenants,
    get_tenant_by_id,
    update_tenant,
)
from controllers.userController import (
    add_batch_users,
    add_user,
    delete_batch_users,
    delete_user,
    download_users_csv,
    download_users_excel,
    get_all_users,
    get_user_by_id,
    update_user,
)
from extensions import limiter
from middlewares.auth_middleware import role_required, token_required
from utils.config import get_upload_dir
from utils.i18n import get_translations, normalize_lang
from utils.search_logger import log_search_event
from utils.upload_utils import save_validated_image

routes = Blueprint("routes", __name__)


# ===== Health Check (Liveness / Readiness) =====
@routes.route("/health", methods=["GET"])
def health_check():
    return jsonify(
        {
            "status": "ok",
            "tenants_loaded": int(len(engine.df)),
            "clusters_ready": bool(engine.cluster_cache),
        }
    ), 200


# ===== Halaman Publik & SSR Admin =====
@routes.route("/", methods=["GET"])
def home():
    current_lang = normalize_lang(request.cookies.get("jtr_lang") or session.get("jtr_lang"))
    t = get_translations(current_lang)

    hasil_cluster = run_clustering()
    cluster_popular = hasil_cluster["clusters"].get("popular", pd.DataFrame())
    cluster_new = hasil_cluster["clusters"].get("new", pd.DataFrame())
    top_tenant = get_top_recommendation(top_n=10)

    initial_batch = 8
    popular_initial = cluster_popular.iloc[:initial_batch].to_dict(orient="records")
    new_initial = cluster_new.iloc[:initial_batch].to_dict(orient="records")

    return render_template(
        "index.html",
        t=t,
        current_lang=current_lang,
        top_tenant=top_tenant.to_dict(orient="records"),
        cluster_popular=popular_initial,
        cluster_new=new_initial,
        popular_total=int(len(cluster_popular)),
        new_total=int(len(cluster_new)),
        popular_has_more=len(cluster_popular) > initial_batch,
        new_has_more=len(cluster_new) > initial_batch,
        initial_batch=initial_batch,
    )


@routes.route("/api/v1/lang", methods=["POST"])
def api_set_language():
    data = request.get_json(silent=True) or {}
    raw_lang = data.get("lang") or request.form.get("lang")
    lang = normalize_lang(raw_lang)
    session["jtr_lang"] = lang
    resp = jsonify({"status": "ok", "lang": lang})
    resp.set_cookie("jtr_lang", lang, max_age=30 * 24 * 3600, samesite="Lax")
    return resp, 200


@routes.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login_page():
    if request.method == "POST":
        response = login()
        if isinstance(response, tuple):
            res_obj, status = response
        else:
            res_obj, status = response, 200

        result = res_obj.get_json()
        if "error" in result:
            return jsonify(result), status

        session["token"] = result["token"]
        session["role"] = result["role"]
        return jsonify({"redirect": url_for("routes.dashboard")}), 200

    return render_template("pages/login.html")


@routes.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("routes.login_page"))


@routes.route("/register", methods=["GET"])
def register_page():
    return render_template("pages/register.html")


@routes.route("/dashboard", methods=["GET"])
@token_required
@role_required(["admin", "superadmin"])
def dashboard():
    user_role = str(request.user.get("role", "")).lower()
    is_superadmin = user_role == "superadmin"

    all_users = get_all_users()  # sudah bebas kolom password
    total_tenants = len(get_all_tenants())

    # Admin Aktif hanya menghitung role 'admin' dengan status_approval == 1
    total_admins = sum(
        1
        for u in all_users
        if u.get("role") == "admin" and int(u.get("status_approval", 0)) == 1
    )
    total_pending_users = sum(
        1 for u in all_users if int(u.get("status_approval", 0)) == 0
    )
    total_superadmins = sum(
        1
        for u in all_users
        if u.get("role") == "superadmin" and int(u.get("status_approval", 0)) == 1
    )

    total_users = all_users if is_superadmin else []
    tenant_recommendasi = get_top_recommendation(top_n=30)
    analytics = get_dashboard_analytics(is_superadmin=is_superadmin)

    return render_template(
        "pages/dashboard.html",
        total_users=total_users,
        is_superadmin=is_superadmin,
        total_tenants=total_tenants,
        total_admins=total_admins,
        total_pending_users=total_pending_users,
        total_superadmins=total_superadmins,
        tenant_recommendasi=tenant_recommendasi.to_dict(orient="records"),
        analytics=analytics,
    )


@routes.route("/dashboardUser", methods=["GET"])
@token_required
@role_required(["superadmin"])
def user_dashboard():
    users = get_all_users()
    return render_template("pages/dashboardUser.html", users=users)


@routes.route("/dashboardTenant", methods=["GET"])
@token_required
@role_required(["admin", "superadmin"])
def tenant_dashboard():
    tenants = get_all_tenants()
    return render_template("pages/dashboardTenant.html", tenants=tenants)


@routes.route("/editTenant", methods=["GET", "POST"])
@token_required
@role_required(["admin", "superadmin"])
def editTenant():
    tenant_id = request.args.get("id", type=int)

    if not tenant_id:
        flash("ID tenant tidak valid.", "danger")
        return redirect(url_for("routes.tenant_dashboard"))

    existing_tenant = get_tenant_by_id(tenant_id)
    if "error" in existing_tenant:
        flash(existing_tenant["error"], "danger")
        return redirect(url_for("routes.tenant_dashboard"))

    if request.method == "GET":
        return render_template("pages/edit-tenant.html", tenant=existing_tenant)

    update_data = {
        "nama_brand": request.form.get("nama_brand", ""),
        "jenis_usaha": request.form.get("jenis_usaha", ""),
        "lokasi": request.form.get("lokasi", ""),
        "rating": request.form.get("rating", ""),
        "total_review": request.form.get("total_review", ""),
        "rentang_harga": request.form.get("rentang_harga", "non_applicable"),
    }

    gambar = request.files.get("gambar")
    if gambar and gambar.filename:
        saved_filename, img_err = save_validated_image(
            gambar, update_data["nama_brand"] or existing_tenant["nama_brand"], get_upload_dir()
        )
        if img_err:
            flash(img_err, "danger")
            merged = {**existing_tenant, **update_data}
            return render_template("pages/edit-tenant.html", tenant=merged), 400
        update_data["gambar"] = saved_filename

    result = update_tenant(tenant_id, update_data)
    if "error" in result:
        flash(result["error"], "danger")
        merged = {**existing_tenant, **update_data}
        return render_template("pages/edit-tenant.html", tenant=merged), 400

    flash(result["success"], "success")
    return redirect(url_for("routes.tenant_dashboard"))


@routes.route("/addTenant", methods=["GET", "POST"])
@token_required
@role_required(["admin", "superadmin"])
def addTenant():
    if request.method == "POST":
        form_data = {
            "nama_brand": request.form.get("nama_brand", ""),
            "jenis_usaha": request.form.get("jenis_usaha", ""),
            "lokasi": request.form.get("lokasi", ""),
            "rating": request.form.get("rating", ""),
            "total_review": request.form.get("total_review", ""),
            "rentang_harga": request.form.get("rentang_harga", "non_applicable"),
        }

        gambar = request.files.get("gambar")
        saved_filename, img_err = save_validated_image(
            gambar, form_data["nama_brand"], get_upload_dir()
        )
        if img_err:
            flash(img_err, "danger")
            return render_template("pages/add-tenant.html", form_data=form_data), 400

        form_data["gambar"] = saved_filename
        result = add_tenant(form_data)
        if "error" in result:
            flash(result["error"], "danger")
            return render_template("pages/add-tenant.html", form_data=form_data), 400

        flash(result["success"], "success")
        return redirect(url_for("routes.tenant_dashboard"))

    return render_template("pages/add-tenant.html", form_data={})


@routes.route("/editUser", methods=["GET", "POST"])
@token_required
@role_required("superadmin")
def editUser():
    user_id = request.args.get("id", type=int)

    if not user_id:
        flash("ID user tidak valid.", "danger")
        return redirect(url_for("routes.user_dashboard"))

    existing_user = get_user_by_id(user_id)
    if "error" in existing_user:
        flash(existing_user["error"], "danger")
        return redirect(url_for("routes.user_dashboard"))

    if request.method == "GET":
        return render_template("pages/edit-user.html", user=existing_user)

    status = request.form.get("statusApproval")
    if status == "disetujui":
        status_value = 1
    elif status == "menunggu":
        status_value = 0
    else:
        status_value = existing_user.get("status_approval", 0)

    update_data = {
        "username": request.form.get("username", ""),
        "password": request.form.get("password", ""),
        "role": request.form.get("roleUser", ""),
        "status_approval": status_value,
    }

    result = update_user(user_id, update_data)
    if "error" in result:
        flash(result["error"], "danger")
        merged = {
            **existing_user,
            "username": update_data["username"] or existing_user["username"],
            "role": update_data["role"] or existing_user["role"],
            "status_approval": status_value,
        }
        return render_template("pages/edit-user.html", user=merged), 400

    flash(result["success"], "success")
    return redirect(url_for("routes.user_dashboard"))


@routes.route("/addUser", methods=["GET", "POST"])
@token_required
@role_required("superadmin")
def addUser():
    if request.method == "POST":
        form_data = {
            "username": request.form.get("username", ""),
            "password": request.form.get("password", ""),
            "role": request.form.get("roleUser", ""),
        }
        result = add_user(form_data)
        if "error" in result:
            flash(result["error"], "danger")
            return (
                render_template(
                    "pages/add-user.html",
                    form_data={
                        "username": form_data["username"],
                        "role": form_data["role"],
                    },
                ),
                400,
            )

        flash(result["success"], "success")
        return redirect(url_for("routes.user_dashboard"))

    return render_template("pages/add-user.html", form_data={})


# ===== API v1: Auth =====
@routes.route("/api/v1/auth/register", methods=["POST"])
@routes.route("/register", methods=["POST"])
@limiter.limit("5 per minute")
def register_route():
    return register()


@routes.route("/api/v1/auth/login", methods=["POST"])
@limiter.limit("5 per minute")
def api_login_route():
    return login()


@routes.route("/api/v1/auth/approve/<int:user_id>", methods=["PUT"])
@token_required
@role_required("superadmin")
def approve_route(user_id):
    return approve_user(user_id)


# ===== API v1: Dashboard Analytics =====
@routes.route("/api/v1/admin/stats", methods=["GET"])
@routes.route("/admin", methods=["GET"])
@token_required
@role_required(["admin", "superadmin"])
def api_admin_stats():
    user_role = str(request.user.get("role", "")).lower()
    if user_role == "superadmin":
        return jsonify(get_superadmin_dashboard()), 200
    return jsonify(get_admin_dashboard()), 200


# ===== API v1: CRUD User & Export =====
@routes.route("/api/v1/users", methods=["GET"])
@token_required
@role_required("superadmin")
def api_users_list():
    return jsonify(get_all_users()), 200


@routes.route("/api/v1/users/<int:user_id>", methods=["GET"])
@token_required
@role_required("superadmin")
def api_user_detail(user_id):
    res = get_user_by_id(user_id)
    return jsonify(res), (404 if "error" in res else 200)


@routes.route("/api/v1/users", methods=["POST"])
@token_required
@role_required("superadmin")
def api_user_create():
    data = request.get_json(silent=True)
    res = add_user(data)
    return jsonify(res), (400 if "error" in res else 201)


@routes.route("/api/v1/users/batch", methods=["POST"])
@token_required
@role_required("superadmin")
def api_user_create_batch():
    data = request.get_json(silent=True)
    res = add_batch_users(data)
    return jsonify(res), (400 if "error" in res else 201)


@routes.route("/api/v1/users/<int:user_id>", methods=["PUT"])
@token_required
@role_required("superadmin")
def api_user_update(user_id):
    data = request.get_json(silent=True)
    res = update_user(user_id, data)
    return jsonify(res), (400 if "error" in res else 200)


@routes.route("/api/v1/users/<int:user_id>", methods=["DELETE"])
@token_required
@role_required("superadmin")
def api_user_delete(user_id):
    res = delete_user(user_id)
    return jsonify(res), (404 if "error" in res else 200)


@routes.route("/api/v1/users/batch", methods=["DELETE"])
@token_required
@role_required("superadmin")
def api_user_delete_batch():
    data = request.get_json(silent=True)
    res = delete_batch_users(data)
    return jsonify(res), (400 if "error" in res else 200)


@routes.route("/api/v1/users/export/csv", methods=["GET"])
@routes.route("/download/users/csv", methods=["GET"])
@token_required
@role_required(["superadmin"])
def api_export_users_csv():
    return download_users_csv()


@routes.route("/api/v1/users/export/excel", methods=["GET"])
@routes.route("/download/users/excel", methods=["GET"])
@token_required
@role_required(["superadmin"])
def api_export_users_excel():
    return download_users_excel()


# ===== API v1: CRUD Tenant & Export =====
@routes.route("/api/v1/tenants", methods=["GET"])
@token_required
@role_required(["admin", "superadmin"])
def api_tenants_list():
    return jsonify(get_all_tenants()), 200


@routes.route("/api/v1/tenants/<int:tenant_id>", methods=["GET"])
@token_required
@role_required(["admin", "superadmin"])
def api_tenant_detail(tenant_id):
    res = get_tenant_by_id(tenant_id)
    return jsonify(res), (404 if "error" in res else 200)


@routes.route("/api/v1/tenants", methods=["POST"])
@token_required
@role_required(["admin", "superadmin"])
def api_tenant_create():
    data = request.get_json(silent=True)
    res = add_tenant(data)
    return jsonify(res), (400 if "error" in res else 201)


@routes.route("/api/v1/tenants/batch", methods=["POST"])
@token_required
@role_required(["admin", "superadmin"])
def api_tenant_create_batch():
    data = request.get_json(silent=True)
    res = add_batch_tenants(data)
    return jsonify(res), (400 if "error" in res else 201)


@routes.route("/api/v1/tenants/<int:tenant_id>", methods=["PUT"])
@token_required
@role_required(["admin", "superadmin"])
def api_tenant_update(tenant_id):
    data = request.get_json(silent=True)
    res = update_tenant(tenant_id, data)
    return jsonify(res), (400 if "error" in res else 200)


@routes.route("/api/v1/tenants/<int:tenant_id>", methods=["DELETE"])
@token_required
@role_required(["admin", "superadmin"])
def api_tenant_delete(tenant_id):
    res = delete_tenant(tenant_id)
    return jsonify(res), (404 if "error" in res else 200)


@routes.route("/api/v1/tenants/batch", methods=["DELETE"])
@token_required
@role_required(["admin", "superadmin"])
def api_tenant_delete_batch():
    data = request.get_json(silent=True)
    res = delete_batch_tenants(data)
    return jsonify(res), (400 if "error" in res else 200)


@routes.route("/api/v1/tenants/export/csv", methods=["GET"])
@routes.route("/download/csv", methods=["GET"])
@token_required
@role_required(["admin", "superadmin"])
def api_export_tenants_csv():
    return download_dataset_csv()


@routes.route("/api/v1/tenants/export/excel", methods=["GET"])
@routes.route("/download/excel", methods=["GET"])
@token_required
@role_required(["admin", "superadmin"])
def api_export_tenants_excel():
    return download_dataset_excel()


# ===== API v1: Rekomendasi, Direktori Publik & Clustering =====
@routes.route("/api/v1/tenants/public", methods=["GET"])
def api_public_tenants():
    section = (request.args.get("section") or "popular").strip().lower()
    if section not in ("popular", "new"):
        return jsonify({"error": "Parameter section harus 'popular' atau 'new'."}), 400

    page = max(1, request.args.get("page", default=1, type=int))
    per_page = min(24, max(1, request.args.get("per_page", default=8, type=int)))

    hasil_cluster = run_clustering()
    df_section = hasil_cluster["clusters"].get(section, pd.DataFrame())
    total = int(len(df_section))
    start = (page - 1) * per_page
    end = start + per_page
    items = df_section.iloc[start:end].to_dict(orient="records")

    return (
        jsonify(
            {
                "section": section,
                "page": page,
                "per_page": per_page,
                "total": total,
                "has_more": end < total,
                "items": items,
            }
        ),
        200,
    )


@routes.route("/api/v1/tenants/<int:tenant_id>/similar", methods=["GET"])
def api_similar_tenants(tenant_id):
    limit = min(6, max(1, request.args.get("limit", default=4, type=int)))
    similar = get_similar_tenants(tenant_id, top_n=limit)
    if similar is None:
        return jsonify({"error": f"Tenant dengan id {tenant_id} tidak ditemukan."}), 404
    return jsonify({"seed_id": int(tenant_id), "similar": similar, "total": len(similar)}), 200


@routes.route("/api/v1/tenants/top", methods=["GET"])
@routes.route("/toptenants", methods=["GET"])
def top_tenants():
    hasil = get_top_recommendation(top_n=10)
    return jsonify(hasil.to_dict(orient="records")), 200


@routes.route("/api/v1/recommendations", methods=["GET"])
@routes.route("/recommend", methods=["GET"])
def recommend():
    lokasi = request.args.get("lokasi")
    aktivitas = request.args.get("aktivitas")
    harga = request.args.get("harga")
    q = request.args.get("q")
    hasil = get_recommendations_by_filters(lokasi, aktivitas, harga, top_n=30, q=q)

    if hasil is None:
        return (
            jsonify(
                {"error": "Minimal isi kata kunci pencarian atau salah satu filter (lokasi / aktivitas / harga)."}
            ),
            400,
        )
    if isinstance(hasil, str):
        return jsonify({"error": hasil}), 400

    # Catat tren pencarian penumpang apabila endpoint dipanggil dengan filter pengguna
    if isinstance(hasil, dict) and (lokasi or aktivitas or harga):
        applied = hasil.get("applied_filters") or {}
        try:
            log_search_event(
                lokasi=applied.get("lokasi") or lokasi,
                aktivitas=applied.get("aktivitas") or aktivitas,
                rentang_harga=applied.get("harga") or harga,
                result_count=int(hasil.get("total", 0)),
                relaxed_filter=bool(hasil.get("relaxed_filter", False)),
            )
        except Exception:
            pass

    return jsonify(hasil), 200


@routes.route("/api/v1/clustering", methods=["GET"])
@routes.route("/clustering", methods=["GET"])
def clustering():
    hasil = run_clustering()
    response_payload = {
        "kmeans_eval": hasil["kmeans_eval"],
        "clusters": {
            str(k): v.to_dict(orient="records") for k, v in hasil["clusters"].items()
        },
        "all_kmeans": {
            str(k): v.to_dict(orient="records") for k, v in hasil["all_kmeans"].items()
        },
    }
    return jsonify(response_payload), 200
