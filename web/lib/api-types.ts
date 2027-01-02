// Made by "npm run api-client". Do not edit.
export interface paths {
    "/api/v1/auth/sign-up": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sign Up */
        post: operations["sign_up_api_v1_auth_sign_up_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/confirm-email/resend": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Send Again */
        post: operations["send_again_api_v1_auth_confirm_email_resend_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/confirm-email": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Confirm Email */
        post: operations["confirm_email_api_v1_auth_confirm_email_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/sign-in": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sign In */
        post: operations["sign_in_api_v1_auth_sign_in_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/password-reset": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ask For Reset */
        post: operations["ask_for_reset_api_v1_auth_password_reset_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/password-reset/finish": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Finish Reset */
        post: operations["finish_reset_api_v1_auth_password_reset_finish_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/refresh": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Refresh */
        post: operations["refresh_api_v1_auth_refresh_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/sign-out": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sign Out */
        post: operations["sign_out_api_v1_auth_sign_out_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/sign-out-everywhere": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sign Out Everywhere */
        post: operations["sign_out_everywhere_api_v1_auth_sign_out_everywhere_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Me */
        get: operations["me_api_v1_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/two-step/start": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Start Two Step */
        post: operations["start_two_step_api_v1_auth_two_step_start_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/two-step/turn-on": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Turn On Two Step */
        post: operations["turn_on_two_step_api_v1_auth_two_step_turn_on_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/two-step/new-codes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** New Recovery Codes */
        post: operations["new_recovery_codes_api_v1_auth_two_step_new_codes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/two-step/enter": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Enter Code
         * @description Finishes signing in, or opens HQ again for an admin.
         */
        post: operations["enter_code_api_v1_auth_two_step_enter_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/internal/sweep-jobs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sweep Jobs */
        post: operations["sweep_jobs_api_internal_sweep_jobs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/live": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Live */
        get: operations["live_api_live_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Health */
        get: operations["health_api_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me/ai": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Mine */
        get: operations["mine_api_v1_me_ai_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me/service": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** My Service */
        get: operations["my_service_api_v1_me_service_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/sync/join": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Join
         * @description Safe to repeat with the same code and secret, as after a lost answer.
         */
        post: operations["join_api_v1_sync_join_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/sync/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Me */
        get: operations["me_api_v1_sync_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/sync/forms/{form_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Form
         * @description A whole form. It never changes, so the phone needs it once.
         */
        get: operations["form_api_v1_sync_forms__form_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/sync/records": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Send
         * @description Each record gets its own answer. Safe to repeat.
         */
        post: operations["send_api_v1_sync_records_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/sync/records/standing": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Standing
         * @description Whether records and all their files have arrived, and so may be cleared from the phone.
         */
        post: operations["standing_api_v1_sync_records_standing_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/sync/media": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Ask Upload
         * @description A link for one file of a saved record. Safe to repeat, which gives a new link.
         */
        post: operations["ask_upload_api_v1_sync_media_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/sync/media/confirm": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Confirm
         * @description The file was sent. Its check takes a moment, so ask for the standing later.
         */
        post: operations["confirm_api_v1_sync_media_confirm_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Mine */
        get: operations["mine_api_v1_projects_get"];
        put?: never;
        /** Make */
        post: operations["make_api_v1_projects_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One */
        get: operations["one_api_v1_projects__project_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/files": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every */
        get: operations["every_api_v1_projects__project_id__files_get"];
        put?: never;
        /**
         * Ask
         * @description Safe to repeat: the same bytes in one project always lead to the same file.
         */
        post: operations["ask_api_v1_projects__project_id__files_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/files/{file_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show */
        get: operations["show_api_v1_projects__project_id__files__file_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/files/{file_id}/complete": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Complete */
        post: operations["complete_api_v1_projects__project_id__files__file_id__complete_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/files/{file_id}/download": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Download */
        get: operations["download_api_v1_projects__project_id__files__file_id__download_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/pictures/{picture_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Picture */
        get: operations["picture_api_v1_projects__project_id__pictures__picture_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every */
        get: operations["every_api_v1_projects__project_id__documents_get"];
        put?: never;
        /** Make */
        post: operations["make_api_v1_projects__project_id__documents_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show */
        get: operations["show_api_v1_projects__project_id__documents__document_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Change */
        patch: operations["change_api_v1_projects__project_id__documents__document_id__patch"];
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/confirm": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Confirm */
        post: operations["confirm_api_v1_projects__project_id__documents__document_id__confirm_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/sections": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Add Section */
        post: operations["add_section_api_v1_projects__project_id__documents__document_id__sections_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/sections/{section_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Read Section */
        get: operations["read_section_api_v1_projects__project_id__documents__document_id__sections__section_id__get"];
        /** Write Section */
        put: operations["write_section_api_v1_projects__project_id__documents__document_id__sections__section_id__put"];
        post?: never;
        /** Remove Section */
        delete: operations["remove_section_api_v1_projects__project_id__documents__document_id__sections__section_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/sections/{section_id}/looks-right": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Looks Right */
        post: operations["looks_right_api_v1_projects__project_id__documents__document_id__sections__section_id__looks_right_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/sections/{section_id}/move": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Move Section */
        post: operations["move_section_api_v1_projects__project_id__documents__document_id__sections__section_id__move_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/sections/{section_id}/split": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Split Section */
        post: operations["split_section_api_v1_projects__project_id__documents__document_id__sections__section_id__split_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/sections/{section_id}/join": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Join Section */
        post: operations["join_section_api_v1_projects__project_id__documents__document_id__sections__section_id__join_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/versions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Versions */
        get: operations["versions_api_v1_projects__project_id__documents__document_id__versions_get"];
        put?: never;
        /** Save Version */
        post: operations["save_version_api_v1_projects__project_id__documents__document_id__versions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/versions/{version_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Version */
        get: operations["version_api_v1_projects__project_id__documents__document_id__versions__version_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/versions/{version_id}/bring-back": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Bring Back */
        post: operations["bring_back_api_v1_projects__project_id__documents__document_id__versions__version_id__bring_back_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/schools": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Schools */
        get: operations["schools_api_v1_schools_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/rules": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show */
        get: operations["show_api_v1_projects__project_id__rules_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/rules/school": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Choose School */
        put: operations["choose_school_api_v1_projects__project_id__rules_school_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/rules/level": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Choose Level */
        put: operations["choose_level_api_v1_projects__project_id__rules_level_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/rules/accept-newer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Accept Newer */
        post: operations["accept_newer_api_v1_projects__project_id__rules_accept_newer_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/rules/own/{key}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Set Own */
        put: operations["set_own_api_v1_projects__project_id__rules_own__key__put"];
        post?: never;
        /** Remove Own */
        delete: operations["remove_own_api_v1_projects__project_id__rules_own__key__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/exports": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every */
        get: operations["every_api_v1_projects__project_id__documents__document_id__exports_get"];
        put?: never;
        /** Make */
        post: operations["make_api_v1_projects__project_id__documents__document_id__exports_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/exports/{export_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show */
        get: operations["show_api_v1_projects__project_id__exports__export_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/exports/{export_id}/{type}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Download */
        get: operations["download_api_v1_projects__project_id__exports__export_id___type__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/record-exports": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every Records */
        get: operations["every_records_api_v1_projects__project_id__record_exports_get"];
        put?: never;
        /**
         * Make Records
         * @description The field records of one form. The same wish while the first is being made gives that one.
         */
        post: operations["make_records_api_v1_projects__project_id__record_exports_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/record-exports/{record_export_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show Records */
        get: operations["show_records_api_v1_projects__project_id__record_exports__record_export_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/record-exports/{record_export_id}/download": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Download Records
         * @description Each download of a file with names is written down.
         */
        get: operations["download_records_api_v1_projects__project_id__record_exports__record_export_id__download_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/responses": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every Response */
        get: operations["every_response_api_v1_projects__project_id__documents__document_id__responses_get"];
        put?: never;
        /** Make Response */
        post: operations["make_response_api_v1_projects__project_id__documents__document_id__responses_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/responses/{response_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show Response */
        get: operations["show_response_api_v1_projects__project_id__responses__response_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/responses/{response_id}/{which}/{type}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Download Response */
        get: operations["download_response_api_v1_projects__project_id__responses__response_id___which___type__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/mission": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show */
        get: operations["show_api_v1_projects__project_id__documents__document_id__mission_get"];
        put?: never;
        /** Finish */
        post: operations["finish_api_v1_projects__project_id__documents__document_id__mission_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/research": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Operation Map */
        get: operations["operation_map_api_v1_projects__project_id__research_get"];
        put?: never;
        /** Add */
        post: operations["add_api_v1_projects__project_id__research_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/research/{part_id}/affected": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Affected */
        get: operations["affected_api_v1_projects__project_id__research__part_id__affected_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/research/{part_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Change */
        put: operations["change_api_v1_projects__project_id__research__part_id__put"];
        post?: never;
        /** Remove */
        delete: operations["remove_api_v1_projects__project_id__research__part_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/research/{part_id}/confirm": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Confirm */
        post: operations["confirm_api_v1_projects__project_id__research__part_id__confirm_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/research/links": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Join */
        post: operations["join_api_v1_projects__project_id__research_links_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/research/links/{link_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Part Ways */
        delete: operations["part_ways_api_v1_projects__project_id__research_links__link_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/research/looked": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Looked */
        post: operations["looked_api_v1_projects__project_id__research_looked_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/solutions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every */
        get: operations["every_api_v1_projects__project_id__solutions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/solutions/{solution_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show */
        get: operations["show_api_v1_projects__project_id__solutions__solution_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/solutions/{solution_id}/changes/{change_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Edit */
        put: operations["edit_api_v1_projects__project_id__solutions__solution_id__changes__change_id__put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/solutions/{solution_id}/approve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Approve */
        post: operations["approve_api_v1_projects__project_id__solutions__solution_id__approve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/solutions/{solution_id}/reject": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reject */
        post: operations["reject_api_v1_projects__project_id__solutions__solution_id__reject_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/solutions/{solution_id}/undo": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Undo */
        post: operations["undo_api_v1_projects__project_id__solutions__solution_id__undo_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/recon": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show */
        get: operations["show_api_v1_projects__project_id__documents__document_id__recon_get"];
        put?: never;
        /** Start */
        post: operations["start_api_v1_projects__project_id__documents__document_id__recon_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/issues/{issue_id}/resolve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Resolve */
        post: operations["resolve_api_v1_projects__project_id__issues__issue_id__resolve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/issues/{issue_id}/reopen": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reopen */
        post: operations["reopen_api_v1_projects__project_id__issues__issue_id__reopen_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/issues/{issue_id}/solution": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Solve */
        post: operations["solve_api_v1_projects__project_id__issues__issue_id__solution_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/inspection": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show */
        get: operations["show_api_v1_projects__project_id__documents__document_id__inspection_get"];
        put?: never;
        /** Start */
        post: operations["start_api_v1_projects__project_id__documents__document_id__inspection_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/orders": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every */
        get: operations["every_api_v1_projects__project_id__orders_get"];
        put?: never;
        /** Add */
        post: operations["add_api_v1_projects__project_id__orders_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/orders/{comment_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Show
         * @description One comment, with what was changed for it.
         */
        get: operations["show_api_v1_projects__project_id__orders__comment_id__get"];
        /** Change */
        put: operations["change_api_v1_projects__project_id__orders__comment_id__put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/orders/separate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Separate
         * @description Takes pasted comments apart, for the researcher to check. Nothing is saved.
         */
        post: operations["separate_api_v1_projects__project_id__orders_separate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/orders/{comment_id}/resolve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Resolve */
        post: operations["resolve_api_v1_projects__project_id__orders__comment_id__resolve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/orders/{comment_id}/reopen": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reopen */
        post: operations["reopen_api_v1_projects__project_id__orders__comment_id__reopen_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/orders/{comment_id}/solution": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Solve */
        post: operations["solve_api_v1_projects__project_id__documents__document_id__orders__comment_id__solution_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/analysis-methods": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Methods */
        get: operations["methods_api_v1_projects__project_id__analysis_methods_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/analysis-methods/suggest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Suggest
         * @description Which method fits these variables, and why. Nothing is saved.
         */
        post: operations["suggest_api_v1_projects__project_id__analysis_methods_suggest_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/analysis-plans": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every */
        get: operations["every_api_v1_projects__project_id__analysis_plans_get"];
        put?: never;
        /** Make */
        post: operations["make_api_v1_projects__project_id__analysis_plans_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/analysis-plans/{plan_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show */
        get: operations["show_api_v1_projects__project_id__analysis_plans__plan_id__get"];
        /** Write */
        put: operations["write_api_v1_projects__project_id__analysis_plans__plan_id__put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/analysis-plans/{plan_id}/steps": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Add Step */
        post: operations["add_step_api_v1_projects__project_id__analysis_plans__plan_id__steps_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/analysis-plans/{plan_id}/steps/{step_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Change Step */
        put: operations["change_step_api_v1_projects__project_id__analysis_plans__plan_id__steps__step_id__put"];
        post?: never;
        /** Remove Step */
        delete: operations["remove_step_api_v1_projects__project_id__analysis_plans__plan_id__steps__step_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/analysis-plans/{plan_id}/lock": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Lock */
        post: operations["lock_api_v1_projects__project_id__analysis_plans__plan_id__lock_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/sample-size": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Sizes Kept */
        get: operations["sizes_kept_api_v1_projects__project_id__sample_size_get"];
        put?: never;
        /** Keep Size */
        post: operations["keep_size_api_v1_projects__project_id__sample_size_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/sample-size/calculate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Calculate
         * @description Shows the whole working. Nothing is saved.
         */
        post: operations["calculate_api_v1_projects__project_id__sample_size_calculate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/references": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every */
        get: operations["every_api_v1_projects__project_id__references_get"];
        put?: never;
        /** Add */
        post: operations["add_api_v1_projects__project_id__references_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/references/search": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Search
         * @description Asks every supplier at once, and names those that did not answer. Nothing is saved.
         */
        post: operations["search_api_v1_projects__project_id__references_search_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/references/written": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Add Written */
        post: operations["add_written_api_v1_projects__project_id__references_written_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/references/{reference_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show */
        get: operations["show_api_v1_projects__project_id__references__reference_id__get"];
        /** Change */
        put: operations["change_api_v1_projects__project_id__references__reference_id__put"];
        post?: never;
        /** Remove */
        delete: operations["remove_api_v1_projects__project_id__references__reference_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/references/{reference_id}/check": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Check */
        post: operations["check_api_v1_projects__project_id__references__reference_id__check_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/references/{reference_id}/take-real": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Take Real */
        post: operations["take_real_api_v1_projects__project_id__references__reference_id__take_real_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/references/{reference_id}/held": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Have It */
        post: operations["have_it_api_v1_projects__project_id__references__reference_id__held_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/claims": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every Claim */
        get: operations["every_claim_api_v1_projects__project_id__documents__document_id__claims_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/sections/{section_id}/citations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Look Of */
        post: operations["look_of_api_v1_projects__project_id__documents__document_id__sections__section_id__citations_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/claims/check": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Check Claims */
        post: operations["check_claims_api_v1_projects__project_id__documents__document_id__claims_check_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/drafts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Parts
         * @description What can be drafted now, and what the study has to say first.
         */
        get: operations["parts_api_v1_projects__project_id__drafts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/documents/{document_id}/sections/{section_id}/draft": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Draft */
        post: operations["draft_api_v1_projects__project_id__documents__document_id__sections__section_id__draft_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/instruments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every */
        get: operations["every_api_v1_projects__project_id__instruments_get"];
        put?: never;
        /** Make */
        post: operations["make_api_v1_projects__project_id__instruments_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/instruments/{instrument_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show */
        get: operations["show_api_v1_projects__project_id__instruments__instrument_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/instruments/{instrument_id}/draft": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Save
         * @description Saves the whole draft. `If-Match` is the draft's `row_version`.
         */
        put: operations["save_api_v1_projects__project_id__instruments__instrument_id__draft_put"];
        /**
         * Start Again
         * @description A new draft, copied from the newest published version.
         */
        post: operations["start_again_api_v1_projects__project_id__instruments__instrument_id__draft_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/instruments/{instrument_id}/draft/check": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Look Over */
        get: operations["look_over_api_v1_projects__project_id__instruments__instrument_id__draft_check_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/instruments/{instrument_id}/versions/{number}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Published */
        get: operations["published_api_v1_projects__project_id__instruments__instrument_id__versions__number__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/instruments/{instrument_id}/versions/{number}/publish": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Publish
         * @description Final. `If-Match` is the draft's `row_version`. Sent twice, it publishes once.
         */
        post: operations["publish_api_v1_projects__project_id__instruments__instrument_id__versions__number__publish_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/instruments/{instrument_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Archive */
        post: operations["archive_api_v1_projects__project_id__instruments__instrument_id__archive_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/instruments/{instrument_id}/bring-back": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Bring Back */
        post: operations["bring_back_api_v1_projects__project_id__instruments__instrument_id__bring_back_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/operators": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Operators */
        get: operations["operators_api_v1_projects__project_id__operators_get"];
        put?: never;
        /**
         * Add Operator
         * @description The operator cannot join before a code is made.
         */
        post: operations["add_operator_api_v1_projects__project_id__operators_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/operators/{operator_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Operator */
        get: operations["operator_api_v1_projects__project_id__operators__operator_id__get"];
        /** Rename Operator */
        put: operations["rename_operator_api_v1_projects__project_id__operators__operator_id__put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/operators/{operator_id}/code": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Make Code
         * @description For one phone, within 7 days. Shown this once, and it ends the code before it.
         */
        post: operations["make_code_api_v1_projects__project_id__operators__operator_id__code_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/operators/{operator_id}/stand-down": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Stand Down
         * @description No more forms, on any phone. Finished records still arrive for 14 days, and are marked.
         */
        post: operations["stand_down_api_v1_projects__project_id__operators__operator_id__stand_down_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/operators/{operator_id}/bring-back": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Bring Back
         * @description With the forms and phones as they were, except a phone that was cut off by itself.
         */
        post: operations["bring_back_api_v1_projects__project_id__operators__operator_id__bring_back_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/operators/{operator_id}/phones": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Phones */
        get: operations["phones_api_v1_projects__project_id__operators__operator_id__phones_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/operators/{operator_id}/phones/{phone_id}/cut-off": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Cut Off */
        post: operations["cut_off_api_v1_projects__project_id__operators__operator_id__phones__phone_id__cut_off_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/operators/{operator_id}/forms": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Give Form
         * @description Given again, it changes the target or brings the form back.
         */
        post: operations["give_form_api_v1_projects__project_id__operators__operator_id__forms_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/operators/{operator_id}/forms/{instrument_id}/take-back": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Take Back Form */
        post: operations["take_back_form_api_v1_projects__project_id__operators__operator_id__forms__instrument_id__take_back_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/records": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Every Record
         * @description `waiting`: every record that waits for the researcher, as the counts have it.
         */
        get: operations["every_record_api_v1_projects__project_id__records_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/records/counts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Counts
         * @description For each form and operator that has sent something.
         */
        get: operations["counts_api_v1_projects__project_id__records_counts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/records/days": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Days
         * @description How many records arrived on each of the last days, by the clock of the study.
         */
        get: operations["days_api_v1_projects__project_id__records_days_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/records/{record_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Record */
        get: operations["record_api_v1_projects__project_id__records__record_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/records/{record_id}/media/{media_id}/download": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Media Link */
        get: operations["media_link_api_v1_projects__project_id__records__record_id__media__media_id__download_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/records/{record_id}/identity": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Identity
         * @description Who the person is. A POST, because each look is written down.
         */
        post: operations["identity_api_v1_projects__project_id__records__record_id__identity_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/records/{record_id}/review": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Review */
        post: operations["review_api_v1_projects__project_id__records__record_id__review_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/records/{record_id}/choose": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Choose
         * @description Ends a conflict. Gives back the copy that was kept.
         */
        post: operations["choose_api_v1_projects__project_id__records__record_id__choose_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/logins": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every Login */
        get: operations["every_login_api_v1_hq_logins_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/people": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Find People */
        get: operations["find_people_api_v1_hq_people_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/people/{person_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show Person */
        get: operations["show_person_api_v1_hq_people__person_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/people/{person_id}/projects": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Projects Of */
        get: operations["projects_of_api_v1_hq_people__person_id__projects_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/people/{person_id}/ban": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ban */
        post: operations["ban_api_v1_hq_people__person_id__ban_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/people/{person_id}/undo-ban": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Undo Ban */
        post: operations["undo_ban_api_v1_hq_people__person_id__undo_ban_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/people/{person_id}/remove": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Remove */
        post: operations["remove_api_v1_hq_people__person_id__remove_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/people/{person_id}/undo-remove": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Undo Remove */
        post: operations["undo_remove_api_v1_hq_people__person_id__undo_remove_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/people/{person_id}/admin": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Set Admin */
        post: operations["set_admin_api_v1_hq_people__person_id__admin_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/people/{person_id}/sign-out": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sign Out */
        post: operations["sign_out_api_v1_hq_people__person_id__sign_out_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/people/{person_id}/password-reset": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Send Reset */
        post: operations["send_reset_api_v1_hq_people__person_id__password_reset_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/logbook": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Logbook */
        get: operations["logbook_api_v1_hq_logbook_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/internal/daily": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Daily */
        post: operations["daily_api_internal_daily_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/internal/alert": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Tell Owner */
        post: operations["tell_owner_api_internal_alert_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/internal/backup-made": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Backup Made */
        post: operations["backup_made_api_internal_backup_made_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/notices": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Notices
         * @description Open to everyone, because the sign-in page needs it. Says nothing about any person.
         */
        get: operations["notices_api_v1_notices_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/announcements": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Announcements */
        get: operations["announcements_api_v1_announcements_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/support": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** My Requests */
        get: operations["my_requests_api_v1_support_get"];
        put?: never;
        /** Ask For Help */
        post: operations["ask_for_help_api_v1_support_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Summary */
        get: operations["summary_api_v1_hq_summary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/switches": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show Switches */
        get: operations["show_switches_api_v1_hq_switches_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/switches/{name}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Turn */
        put: operations["turn_api_v1_hq_switches__name__put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/ai": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Ai Use */
        get: operations["ai_use_api_v1_hq_ai_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/ai/limit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Limit Ai */
        put: operations["limit_ai_api_v1_hq_ai_limit_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/invitations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Invited */
        get: operations["invited_api_v1_hq_invitations_get"];
        put?: never;
        /** Invite */
        post: operations["invite_api_v1_hq_invitations_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/invitations/{invitation_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Take Back */
        delete: operations["take_back_api_v1_hq_invitations__invitation_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/tips": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every Tip */
        get: operations["every_tip_api_v1_hq_tips_get"];
        put?: never;
        /** Add Tip */
        post: operations["add_tip_api_v1_hq_tips_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/tips/{tip_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Change Tip */
        put: operations["change_tip_api_v1_hq_tips__tip_id__put"];
        post?: never;
        /** Drop Tip */
        delete: operations["drop_tip_api_v1_hq_tips__tip_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/announcements": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every Announcement */
        get: operations["every_announcement_api_v1_hq_announcements_get"];
        put?: never;
        /** Announce */
        post: operations["announce_api_v1_hq_announcements_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/announcements/{announcement_id}/end": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** End Announcement */
        post: operations["end_announcement_api_v1_hq_announcements__announcement_id__end_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/support": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every Request */
        get: operations["every_request_api_v1_hq_support_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/support/{request_id}/answer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Answer */
        post: operations["answer_api_v1_hq_support__request_id__answer_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/engine": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Look At Engine */
        get: operations["look_at_engine_api_v1_hq_engine_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/jobs/{job_id}/again": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Try Again */
        post: operations["try_again_api_v1_hq_jobs__job_id__again_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/jobs/{job_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Cancel */
        post: operations["cancel_api_v1_hq_jobs__job_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/rules": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Every Book */
        get: operations["every_book_api_v1_hq_rules_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/rules/{whose}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One Book */
        get: operations["one_book_api_v1_hq_rules__whose__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/rule-versions/{version_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One Version */
        get: operations["one_version_api_v1_hq_rule_versions__version_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/schools": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Add School */
        post: operations["add_school_api_v1_hq_schools_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/rules/{whose}/draft": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Save Draft */
        put: operations["save_draft_api_v1_hq_rules__whose__draft_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/rules/{whose}/draft/{draft_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Drop Draft */
        delete: operations["drop_draft_api_v1_hq_rules__whose__draft__draft_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hq/rules/{whose}/publish": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Publish */
        post: operations["publish_api_v1_hq_rules__whose__publish_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /**
         * ActionShown
         * @description One line of the Logbook.
         */
        ActionShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Action */
            action: string;
            /** Actor Id */
            actor_id: string | null;
            /** Actor Name */
            actor_name: string | null;
            /** Target Id */
            target_id: string | null;
            /** Target Name */
            target_name: string | null;
            /** Person Id */
            person_id?: string | null;
            /** Person Name */
            person_name?: string | null;
            /** Details */
            details: {
                [key: string]: unknown;
            };
            /** Reason */
            reason: string | null;
        };
        /**
         * Affected
         * @description Shown before a change is made, and marked after it.
         */
        Affected: {
            /** Components */
            components: components["schemas"]["ComponentShown"][];
            /** Sections */
            sections: [
                string,
                string
            ][];
        };
        /** AiLimit */
        AiLimit: {
            /** Code */
            code: string;
            /** Usd */
            usd: number;
            /**
             * Scope
             * @enum {string}
             */
            scope: "app" | "account";
        };
        /**
         * AiUse
         * @description For HQ. Costs are our own count, from Claude's published prices.
         */
        AiUse: {
            /** App Limit Usd */
            app_limit_usd: number;
            /** Account Limit Usd */
            account_limit_usd: number;
            /** Spent Usd */
            spent_usd: number;
            /** Near Limit */
            near_limit: boolean;
            /** Days */
            days: components["schemas"]["DayUse"][];
            /** Tasks */
            tasks: components["schemas"]["TaskUse"][];
        };
        /** AnnouncementList */
        AnnouncementList: {
            /** Items */
            items: components["schemas"]["AnnouncementShown"][];
        };
        /** AnnouncementShown */
        AnnouncementShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Text */
            text: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Ended At */
            ended_at: string | null;
        };
        /** Answer */
        Answer: {
            /** Answer */
            answer: string;
        };
        /** AskForHelp */
        AskForHelp: {
            /** Message */
            message: string;
        };
        /** AskRecords */
        AskRecords: {
            /**
             * Form
             * Format: uuid
             */
            form: string;
            /**
             * Format
             * @enum {string}
             */
            format: "csv" | "xlsx";
            /**
             * States
             * @default [
             *       "new",
             *       "review",
             *       "accepted",
             *       "flagged"
             *     ]
             */
            states: ("new" | "review" | "conflict" | "accepted" | "flagged" | "set_aside")[];
            /**
             * Refusals
             * @default false
             */
            refusals: boolean;
            /**
             * Choices
             * @default values
             * @enum {string}
             */
            choices: "values" | "labels";
            /** Language */
            language?: string | null;
            /**
             * Identifying
             * @default false
             */
            identifying: boolean;
        };
        /** AskStanding */
        AskStanding: {
            /** Records */
            records: components["schemas"]["RecordName"][];
        };
        /** AskUpload */
        AskUpload: {
            /**
             * Record Id
             * Format: uuid
             */
            record_id: string;
            /** Record Sha256 */
            record_sha256: string;
            /** Question Key */
            question_key: string;
            /** Sha256 */
            sha256: string;
            /** Type */
            type: ("docx" | "pdf") | ("jpeg" | "png" | "webp" | "heic" | "m4a" | "3gp" | "mp3" | "wav" | "ogg" | "amr");
            /** Bytes */
            bytes: number;
        };
        /** AskedFor */
        AskedFor: {
            /**
             * Part
             * @enum {string}
             */
            part: "background" | "problem_statement" | "significance" | "scope" | "limitations" | "definitions" | "theoretical_review" | "empirical_review" | "conceptual_framework" | "research_gap" | "design" | "study_area" | "population" | "sample_size" | "sampling" | "data_collection" | "validity" | "analysis" | "ethics";
            /** Objective Id */
            objective_id?: string | null;
            /**
             * Note
             * @default
             */
            note: string;
            /**
             * Keep
             * @default false
             */
            keep: boolean;
        };
        /** AuditShown */
        AuditShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "succeeded" | "failed";
            /**
             * Version Id
             * Format: uuid
             */
            version_id: string;
            /** Version */
            version: number;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Done */
            done: number;
            /** Steps */
            steps: number;
            /** Now */
            now: string | null;
            /** Error */
            error: string | null;
            /** Changed Since */
            changed_since: boolean;
        };
        /** Author */
        Author: {
            /** Family */
            family: string;
            /**
             * Given
             * @default
             */
            given: string;
            /**
             * Suffix
             * @default
             */
            suffix: string;
            /**
             * Organisation
             * @default false
             */
            organisation: boolean;
            /**
             * Unsure
             * @default false
             */
            unsure: boolean;
        };
        /**
         * BackupMade
         * @description What the backup service saved. A restore is checked against the sum.
         */
        BackupMade: {
            /** Name */
            name: string;
            /** Bytes */
            bytes: number;
            /** Sha256 */
            sha256: string;
        };
        /** Ban */
        Ban: {
            /** Code */
            code: string;
            /** Reason */
            reason: string;
            /**
             * Show Reason
             * @default false
             */
            show_reason: boolean;
        };
        /** Batch */
        Batch: {
            /** Records */
            records: {
                /**
                 * Id
                 * Format: uuid
                 */
                id: string;
                /** Sha256 */
                sha256: string;
                /** Text */
                text: string;
            }[];
        };
        /** BatchAnswer */
        BatchAnswer: {
            /** Results */
            results: components["schemas"]["RecordAnswer"][];
        };
        /** Calculation */
        Calculation: {
            /**
             * Method
             * @enum {string}
             */
            method: "one_proportion" | "one_mean" | "two_proportions" | "two_means" | "case_control" | "cohort" | "survival";
            /** Formula */
            formula: string;
            /** Inputs */
            inputs: components["schemas"]["Input"][];
            /** Steps */
            steps: components["schemas"]["Step"][];
            /** Groups */
            groups: components["schemas"]["Group"][];
            /** Total */
            total: number;
            /** Events */
            events?: number | null;
            /** Cautions */
            cautions: string[];
        };
        /** CaseControl */
        CaseControl: {
            /**
             * Confidence
             * @default 0.95
             */
            confidence: number;
            /** Design Effect */
            design_effect?: number | null;
            /** Cluster Size */
            cluster_size?: number | null;
            /** Cluster Likeness */
            cluster_likeness?: number | null;
            /**
             * Non Response
             * @default 0
             */
            non_response: number;
            /**
             * Power
             * @default 0.8
             */
            power: number;
            /**
             * Ratio
             * @default 1
             */
            ratio: number;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            method: "case_control";
            /** Exposed Controls */
            exposed_controls: number;
            /** Odds Ratio */
            odds_ratio: number;
        };
        /** Cell */
        Cell: {
            /** Text */
            text: string;
            /**
             * Across
             * @default 1
             */
            across: number;
            /**
             * Down
             * @default 1
             */
            down: number;
            /**
             * Unsure
             * @default false
             */
            unsure: boolean;
        };
        /** ChangeShown */
        ChangeShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Target Kind
             * @enum {string}
             */
            target_kind: "section" | "component" | "feedback_item";
            /**
             * Target Id
             * Format: uuid
             */
            target_id: string;
            /** Name */
            name: string;
            /** Before */
            before: {
                [key: string]: unknown;
            } | null;
            /** After */
            after: {
                [key: string]: unknown;
            };
            /** Edited After */
            edited_after: {
                [key: string]: unknown;
            } | null;
        };
        /**
         * Changed
         * @description What is different in one section, paragraph by paragraph.
         */
        Changed: {
            /**
             * Section Id
             * Format: uuid
             */
            section_id: string;
            /** Document Id */
            document_id: string | null;
            /** Section Name */
            section_name: string;
            /** Before */
            before: string[];
            /** After */
            after: string[];
        };
        /** Check */
        Check: {
            /** Rule */
            rule: string;
            /** Ok */
            ok: boolean;
            /** Wanted */
            wanted: unknown;
            /** Found */
            found: unknown;
            /**
             * Pages
             * @default []
             */
            pages: number[];
        };
        /** ChooseLevel */
        ChooseLevel: {
            /** Level */
            level: ("certificate" | "diploma" | "undergraduate" | "masters" | "phd" | "independent") | null;
        };
        /** ChooseSchool */
        ChooseSchool: {
            /** School Id */
            school_id: string | null;
        };
        /** ChosenCopy */
        ChosenCopy: {
            /**
             * Keep
             * Format: uuid
             */
            keep: string;
            /** Seen */
            seen: string[];
            /** Reason */
            reason: string;
        };
        /**
         * Cite
         * @description A citation from the reference library. It holds which source is meant, and the words of the
         *     run are only how that looks in the university's style.
         */
        Cite: {
            /** Id */
            id: string;
            /** Sources */
            sources: components["schemas"]["CitedSource"][];
            /**
             * Narrative
             * @default false
             */
            narrative: boolean;
        };
        /** CiteShown */
        CiteShown: {
            /** Id */
            id: string;
            /** Runs */
            runs: components["schemas"]["Run"][];
        };
        /** CitedSource */
        CitedSource: {
            /**
             * Reference Id
             * Format: uuid
             */
            reference_id: string;
            /**
             * Locator
             * @default
             */
            locator: string;
        };
        /** CitesShown */
        CitesShown: {
            /**
             * Style
             * @enum {string}
             */
            style: "apa" | "vancouver";
            /** Cites */
            cites: components["schemas"]["CiteShown"][];
        };
        /** ClaimShown */
        ClaimShown: {
            /**
             * Section Id
             * Format: uuid
             */
            section_id: string;
            /** Section Name */
            section_name: string;
            /** Cite Id */
            cite_id: string;
            /** Claim */
            claim: string;
            /** Sources */
            sources: components["schemas"]["SourceSays"][];
        };
        /** Claims */
        Claims: {
            /** Claims */
            claims: components["schemas"]["ClaimShown"][];
            /** Checking */
            checking: boolean;
            /** Failed */
            failed: string | null;
        };
        /** Code */
        Code: {
            /** Code */
            code: string;
        };
        /** Cohort */
        Cohort: {
            /**
             * Confidence
             * @default 0.95
             */
            confidence: number;
            /** Design Effect */
            design_effect?: number | null;
            /** Cluster Size */
            cluster_size?: number | null;
            /** Cluster Likeness */
            cluster_likeness?: number | null;
            /**
             * Non Response
             * @default 0
             */
            non_response: number;
            /**
             * Power
             * @default 0.8
             */
            power: number;
            /**
             * Ratio
             * @default 1
             */
            ratio: number;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            method: "cohort";
            /** Risk Unexposed */
            risk_unexposed: number;
            /** Risk Ratio */
            risk_ratio: number;
        };
        /** CommentShown */
        CommentShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Number */
            number: number;
            /** Comment */
            comment: string;
            /** Section Id */
            section_id: string | null;
            /** Section Name */
            section_name: string | null;
            /** Received On */
            received_on: string | null;
            /** Reply */
            reply: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "open" | "resolved";
            /** Resolved At */
            resolved_at: string | null;
            /** Row Version */
            row_version: number;
            /** Like Number */
            like_number: number | null;
        };
        /** CommentText */
        CommentText: {
            /** Comment */
            comment: string;
            /** Section Id */
            section_id: string | null;
            /** Received On */
            received_on: string | null;
            /** Reply */
            reply: string | null;
        };
        /** CommentWithChanges */
        CommentWithChanges: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Number */
            number: number;
            /** Comment */
            comment: string;
            /** Section Id */
            section_id: string | null;
            /** Section Name */
            section_name: string | null;
            /** Received On */
            received_on: string | null;
            /** Reply */
            reply: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "open" | "resolved";
            /** Resolved At */
            resolved_at: string | null;
            /** Row Version */
            row_version: number;
            /** Like Number */
            like_number: number | null;
            /** Changes */
            changes: components["schemas"]["Changed"][];
        };
        /** ComponentShown */
        ComponentShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "title" | "abstract" | "background" | "problem_statement" | "objective" | "question" | "hypothesis" | "significance" | "scope" | "limitation" | "theoretical_framework" | "conceptual_framework" | "literature_theme" | "research_gap" | "design" | "study_area" | "population" | "sampling" | "sample_size" | "data_source" | "collection_method" | "instrument_note" | "variable" | "analysis_note" | "ethics" | "finding" | "discussion" | "conclusion" | "recommendation";
            /** Label */
            label: string | null;
            /** Content */
            content: string;
            /**
             * Details
             * @default {}
             */
            details: {
                [key: string]: unknown;
            };
            /** Position */
            position: number;
            /** Version */
            version: number;
            /**
             * Status
             * @enum {string}
             */
            status: "suggested" | "confirmed" | "removed";
            /** Source Section Id */
            source_section_id: string | null;
            /** Source Page */
            source_page: number | null;
            /** Source Excerpt */
            source_excerpt: string | null;
            /**
             * Section Ids
             * @default []
             */
            section_ids: string[];
        };
        /** ComponentText */
        ComponentText: {
            /** Content */
            content: string;
            /** Details */
            details?: {
                [key: string]: unknown;
            } | null;
        };
        /**
         * Contents
         * @description A list that BRAINS fills in: contents, tables, figures, or the sources that are cited.
         */
        Contents: {
            /** Page */
            page?: number | null;
            /**
             * Sideways
             * @default false
             */
            sideways: boolean;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "contents";
            /**
             * Of
             * @enum {string}
             */
            of: "headings" | "tables" | "figures" | "references";
        };
        /** CountLine */
        CountLine: {
            /**
             * Instrument Id
             * Format: uuid
             */
            instrument_id: string;
            /**
             * Operator Id
             * Format: uuid
             */
            operator_id: string;
            /** Received */
            received: number;
            /** Refused Consent */
            refused_consent: number;
            /** Waiting */
            waiting: number;
            /** Set Aside */
            set_aside: number;
            /**
             * Last Received At
             * Format: date-time
             */
            last_received_at: string;
        };
        /** Counts */
        Counts: {
            /** Items */
            items: components["schemas"]["CountLine"][];
        };
        /**
         * Coverage
         * @description What the literature on one objective has, from the whole world down to Tanzania.
         */
        Coverage: {
            /**
             * Objective Id
             * Format: uuid
             */
            objective_id: string;
            /** Objective */
            objective: string;
            /** Sources */
            sources: number;
            /** Worldwide */
            worldwide: number;
            /** Regional */
            regional: number;
            /** Tanzanian */
            tanzanian: number;
            /** Unplaced */
            unplaced: number;
        };
        /** Covered */
        Covered: {
            /**
             * Component Id
             * Format: uuid
             */
            component_id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "objective" | "question" | "hypothesis" | "variable";
            /** Name */
            name: string;
            /** Questions */
            questions: string[];
            /** Served */
            served: boolean;
        };
        /** DayLine */
        DayLine: {
            /**
             * Day
             * Format: date
             */
            day: string;
            /** Received */
            received: number;
        };
        /** DayUse */
        DayUse: {
            /** Usd */
            usd: number;
            /** Calls */
            calls: number;
            /**
             * Day
             * Format: date
             */
            day: string;
        };
        /** Days */
        Days: {
            /** Time Zone */
            time_zone: string;
            /** Items */
            items: components["schemas"]["DayLine"][];
        };
        /**
         * Details
         * @description Everything that a reference list may need. What is not known stays empty.
         */
        Details: {
            /**
             * Type
             * @default article
             * @enum {string}
             */
            type: "article" | "book" | "chapter" | "thesis" | "report" | "web" | "conference" | "dataset" | "other";
            /** Title */
            title: string;
            /**
             * Authors
             * @default []
             */
            authors: components["schemas"]["Author"][];
            /**
             * Editors
             * @default []
             */
            editors: components["schemas"]["Author"][];
            /** Year */
            year?: number | null;
            /** Month */
            month?: number | null;
            /** Day */
            day?: number | null;
            /** Last Day */
            last_day?: number | null;
            /**
             * Venue
             * @default
             */
            venue: string;
            /**
             * Venue Short
             * @default
             */
            venue_short: string;
            /**
             * Volume
             * @default
             */
            volume: string;
            /**
             * Issue
             * @default
             */
            issue: string;
            /**
             * Pages
             * @default
             */
            pages: string;
            /**
             * Article Number
             * @default
             */
            article_number: string;
            /** Edition */
            edition?: number | null;
            /**
             * Publisher
             * @default
             */
            publisher: string;
            /**
             * Place
             * @default
             */
            place: string;
            /**
             * Number
             * @default
             */
            number: string;
            /**
             * Label
             * @default
             */
            label: string;
            /**
             * Event
             * @default
             */
            event: string;
            /**
             * Event Place
             * @default
             */
            event_place: string;
            /**
             * Doi
             * @default
             */
            doi: string;
            /**
             * Url
             * @default
             */
            url: string;
            /** Accessed */
            accessed?: string | null;
        };
        /** Difference */
        Difference: {
            /**
             * Fact
             * @enum {string}
             */
            fact: "title" | "authors" | "year" | "doi" | "journal" | "volume" | "issue" | "pages";
            /** Yours */
            yours: string;
            /** Theirs */
            theirs: string;
        };
        /** DocumentChanges */
        DocumentChanges: {
            /** Title */
            title?: string | null;
            /** Kind */
            kind?: ("proposal" | "dissertation" | "chapter_set" | "manuscript" | "other") | null;
        };
        /** DocumentList */
        DocumentList: {
            /** Items */
            items: components["schemas"]["DocumentShown"][];
        };
        /** DocumentOpened */
        DocumentOpened: {
            document: components["schemas"]["DocumentShown"];
            /** Sections */
            sections: components["schemas"]["SectionLine"][];
        };
        /** DocumentShown */
        DocumentShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "proposal" | "dissertation" | "chapter_set" | "manuscript" | "other";
            /** Title */
            title: string;
            /** Source File Id */
            source_file_id: string | null;
            /**
             * Parse Status
             * @enum {string}
             */
            parse_status: "not_needed" | "queued" | "parsed" | "failed";
            /** Parse Error */
            parse_error: string | null;
            parse_warnings: components["schemas"]["Missing"];
            /** Pages */
            pages: number | null;
            /** Used Ocr */
            used_ocr: boolean;
            /** Confirmed At */
            confirmed_at: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** DraftPartShown */
        DraftPartShown: {
            /**
             * Key
             * @enum {string}
             */
            key: "background" | "problem_statement" | "significance" | "scope" | "limitations" | "definitions" | "theoretical_review" | "empirical_review" | "conceptual_framework" | "research_gap" | "design" | "study_area" | "population" | "sample_size" | "sampling" | "data_collection" | "validity" | "analysis" | "ethics";
            /** Name */
            name: string;
            /** Ready */
            ready: boolean;
            /** Needs */
            needs: string[];
        };
        /** DraftShown */
        DraftShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Rules */
            rules: components["schemas"]["WrittenRule"][];
            /** Changes */
            changes: components["schemas"]["RuleChange"][];
            /** Faults */
            faults: string[];
        };
        /** DraftText */
        DraftText: {
            /** Title */
            title: string;
            definition: components["schemas"]["FormDefinition"];
            /**
             * Serves
             * @default {}
             */
            serves: {
                [key: string]: string[];
            };
        };
        /** Edited */
        Edited: {
            /** After */
            after: {
                [key: string]: unknown;
            };
        };
        /** EmailOnly */
        EmailOnly: {
            /**
             * Email
             * Format: email
             */
            email: string;
        };
        /** Engine */
        Engine: {
            /** Waiting */
            waiting: number;
            /** Stuck */
            stuck: number;
            /** Running */
            running: number;
            /** Failed Today */
            failed_today: number;
            /** Jobs */
            jobs: components["schemas"]["JobShown"][];
            /** Faults */
            faults: components["schemas"]["FaultShown"][];
            /** Storage Bytes */
            storage_bytes: number;
            /** Last Backup At */
            last_backup_at: string | null;
        };
        /** ExportLink */
        ExportLink: {
            /** Url */
            url: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
        };
        /** ExportList */
        ExportList: {
            /** Items */
            items: components["schemas"]["ExportShown"][];
        };
        /** ExportShown */
        ExportShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Document Id
             * Format: uuid
             */
            document_id: string;
            /** Version */
            version: number;
            /**
             * Status
             * @enum {string}
             */
            status: "preparing" | "ready" | "failed";
            /** Error */
            error: string | null;
            /** Pages */
            pages: number | null;
            /** Checks */
            checks: components["schemas"]["Check"][];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** Fault */
        Fault: {
            /** Key */
            key: string;
            /** What */
            what: string;
            /** Row */
            row?: number | null;
        };
        /**
         * FaultShown
         * @description The same fault, counted. Never what a person typed.
         */
        FaultShown: {
            /** Source */
            source: string;
            /** Message */
            message: string;
            /** Times */
            times: number;
            /**
             * Last At
             * Format: date-time
             */
            last_at: string;
        };
        /** FileAsked */
        FileAsked: {
            file: components["schemas"]["FileShown"];
            upload: components["schemas"]["modules__documents__file_schemas__LinkShown"] | null;
        };
        /** FileList */
        FileList: {
            /** Items */
            items: components["schemas"]["FileShown"][];
        };
        /** FileShown */
        FileShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /**
             * Type
             * @enum {string}
             */
            type: "docx" | "pdf";
            /** Bytes */
            bytes: number;
            /**
             * Status
             * @enum {string}
             */
            status: "waiting" | "scanning" | "clean" | "rejected" | "purged";
            /** Reason */
            reason: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** Finding */
        Finding: {
            /** Code */
            code: string;
            /** Stops */
            stops: boolean;
            /** Text */
            text: string;
            /** Key */
            key?: string | null;
            /** Section */
            section?: number | null;
            /** Component Id */
            component_id?: string | null;
        };
        /** FormCheck */
        FormCheck: {
            /** Number */
            number: number;
            /** Row Version */
            row_version: number;
            /** Can Publish */
            can_publish: boolean;
            /** Problems */
            problems: components["schemas"]["Finding"][];
            /** Advice */
            advice: components["schemas"]["Finding"][];
            /** Coverage */
            coverage: components["schemas"]["Covered"][];
        };
        /** FormDefinition */
        FormDefinition: {
            /**
             * Languages
             * @default [
             *       "en"
             *     ]
             */
            languages: string[];
            /** Requires Consent */
            requires_consent?: boolean;
            /** Consent Text */
            consent_text?: {
                [key: string]: string;
            } | null;
            /** Gps Enabled */
            gps_enabled?: boolean;
            /**
             * Sections
             * @default []
             */
            sections: components["schemas"]["FormSectionText"][];
        };
        /** FormDraft */
        FormDraft: {
            /** Number */
            number: number;
            /** Row Version */
            row_version: number;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            definition: components["schemas"]["FormDefinition"];
            /** Serves */
            serves: {
                [key: string]: string[];
            };
        };
        /** FormOfOperator */
        FormOfOperator: {
            /**
             * Instrument Id
             * Format: uuid
             */
            instrument_id: string;
            /** Title */
            title: string;
            /** Number */
            number: number;
            /** Target */
            target: number | null;
            /**
             * Given At
             * Format: date-time
             */
            given_at: string;
            /** Ended At */
            ended_at: string | null;
            /** Open */
            open: boolean;
        };
        /** FormOption */
        FormOption: {
            /** Value */
            value: string;
            /**
             * Label
             * @default {}
             */
            label: {
                [key: string]: string;
            };
        };
        /** FormQuestionText */
        FormQuestionText: {
            /** Key */
            key: string;
            /**
             * Type
             * @enum {string}
             */
            type: "short_text" | "long_text" | "integer" | "decimal" | "date" | "time" | "single_select" | "multiple_select" | "yes_no" | "rating" | "location" | "image" | "audio" | "file" | "consent" | "calculated" | "repeat_group";
            /**
             * Label
             * @default {}
             */
            label: {
                [key: string]: string;
            };
            /** Hint */
            hint?: {
                [key: string]: string;
            } | null;
            /** Required */
            required?: boolean;
            constraints?: components["schemas"]["Limits"] | null;
            /** Relevance */
            relevance?: (components["schemas"]["WhenAll"] | components["schemas"]["WhenAny"] | components["schemas"]["WhenNot"] | components["schemas"]["WhenAnswer"]) | null;
            /** Calculation */
            calculation?: (components["schemas"]["SumNumber"] | components["schemas"]["SumToday"] | components["schemas"]["SumAnswer"] | components["schemas"]["SumCount"] | components["schemas"]["SumRows"] | components["schemas"]["SumRound"] | components["schemas"]["SumYears"] | components["schemas"]["SumAdd"] | components["schemas"]["SumSubtract"] | components["schemas"]["SumMultiply"] | components["schemas"]["SumDivide"]) | null;
            /** Options */
            options?: components["schemas"]["FormOption"][];
            /** Questions */
            questions?: components["schemas"]["FormQuestionText"][];
            /** Identifier */
            identifier?: boolean;
        };
        /** FormSectionText */
        FormSectionText: {
            /**
             * Title
             * @default {}
             */
            title: {
                [key: string]: string;
            };
            /** Relevance */
            relevance?: (components["schemas"]["WhenAll"] | components["schemas"]["WhenAny"] | components["schemas"]["WhenNot"] | components["schemas"]["WhenAnswer"]) | null;
            /**
             * Questions
             * @default []
             */
            questions: components["schemas"]["FormQuestionText"][];
        };
        /** Found */
        Found: {
            /** Works */
            works: components["schemas"]["Work"][];
            /** Missing */
            missing: components["schemas"]["NoReply"][];
        };
        /**
         * Gap
         * @description Something that has nothing to stand on, or that nothing follows from.
         */
        Gap: {
            /** Component Id */
            component_id: string | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "no_general_objective" | "objective_without_question" | "objective_without_analysis" | "question_without_objective" | "hypothesis_without_question" | "variable_without_definition" | "no_problem" | "no_gap";
        };
        /** GiveForm */
        GiveForm: {
            /**
             * Instrument Id
             * Format: uuid
             */
            instrument_id: string;
            /** Number */
            number: number;
            /** Target */
            target?: number | null;
        };
        /** Group */
        Group: {
            /** Name */
            name: string;
            /** People */
            people: number;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** Held */
        Held: {
            /** File Id */
            file_id?: string | null;
        };
        /** IdentifyingAnswer */
        IdentifyingAnswer: {
            /** Question Key */
            question_key: string;
            /** Value */
            value: unknown;
        };
        /** Identity */
        Identity: {
            /** Answers */
            answers: components["schemas"]["IdentifyingAnswer"][];
            /** Media */
            media: components["schemas"]["MediaLink"][];
            /** Sent Text */
            sent_text: string | null;
        };
        /** Input */
        Input: {
            /** Name */
            name: string;
            /** Meaning */
            meaning: string;
            /** Value */
            value: number;
            /**
             * Expected
             * @default false
             */
            expected: boolean;
            /**
             * Reason
             * @default
             */
            reason: string;
            /**
             * Source
             * @default
             */
            source: string;
        };
        /** Inspection */
        Inspection: {
            /** Being Marked */
            being_marked: boolean;
            /** Error */
            error: string | null;
            score: components["schemas"]["ScoreShown"] | null;
            /** Older */
            older: components["schemas"]["OlderScore"][];
        };
        /** InstrumentLine */
        InstrumentLine: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "questionnaire" | "observation_checklist" | "record_extraction" | "interview_guide" | "focus_group_guide";
            /** Title */
            title: string;
            /** Archived At */
            archived_at: string | null;
            /** Draft Number */
            draft_number: number | null;
            /** Published Number */
            published_number: number | null;
        };
        /** InstrumentShown */
        InstrumentShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "questionnaire" | "observation_checklist" | "record_extraction" | "interview_guide" | "focus_group_guide";
            /** Title */
            title: string;
            /** Archived At */
            archived_at: string | null;
            draft: components["schemas"]["FormDraft"] | null;
            /** Published */
            published: components["schemas"]["PublishedLine"][];
        };
        /** Instruments */
        Instruments: {
            /** Items */
            items: components["schemas"]["InstrumentLine"][];
        };
        /** Invited */
        Invited: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Email */
            email: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** InvitedList */
        InvitedList: {
            /** Items */
            items: components["schemas"]["Invited"][];
        };
        /** IssueShown */
        IssueShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Audit Id */
            audit_id: string | null;
            /** Number */
            number: number;
            /**
             * Category
             * @enum {string}
             */
            category: "title" | "background" | "problem" | "objectives" | "literature" | "methodology" | "consistency" | "format" | "references" | "analysis" | "results" | "discussion";
            /**
             * Severity
             * @enum {string}
             */
            severity: "critical" | "major" | "moderate" | "minor";
            /**
             * Certainty
             * @enum {string}
             */
            certainty: "definite" | "recommendation" | "judgement";
            /** Title */
            title: string;
            /** Explanation */
            explanation: string;
            /** Why It Matters */
            why_it_matters: string;
            /** Recommendation */
            recommendation: string;
            /** Section Id */
            section_id: string | null;
            /** Section Name */
            section_name?: string | null;
            /** Page */
            page: number | null;
            /** Paragraph */
            paragraph: number | null;
            /**
             * Status
             * @enum {string}
             */
            status: "open" | "resolved";
            recheck: components["schemas"]["Recheck"] | null;
            /** Resolved At */
            resolved_at: string | null;
            /**
             * Component Ids
             * @default []
             */
            component_ids: string[];
        };
        /** JobShown */
        JobShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Kind */
            kind: string;
            /** Status */
            status: string;
            /** Attempts */
            attempts: number;
            /** Error Type */
            error_type: string | null;
            /** Error Detail */
            error_detail: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Not Before */
            not_before: string | null;
            /** Finished At */
            finished_at: string | null;
        };
        /** Join */
        Join: {
            /** Code */
            code: string;
            /** Phone Secret */
            phone_secret: string;
            /**
             * Platform
             * @enum {string}
             */
            platform: "android" | "ios";
            /** App Version */
            app_version?: string | null;
        };
        /** JoinCode */
        JoinCode: {
            /** Code */
            code: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
        };
        /** Joined */
        Joined: {
            /** Token */
            token: string;
            /**
             * Operator Id
             * Format: uuid
             */
            operator_id: string;
            /** Operator Name */
            operator_name: string;
            /** Study */
            study: string;
        };
        /** Library */
        Library: {
            /** Items */
            items: components["schemas"]["ReferenceShown"][];
            /** Coverage */
            coverage: components["schemas"]["Coverage"][];
        };
        /** Limits */
        Limits: {
            /** Min */
            min?: number | string | null;
            /** Max */
            max?: number | string | null;
            /** Not Future */
            not_future?: boolean;
            /** Min Length */
            min_length?: number | null;
            /** Max Length */
            max_length?: number | null;
            /** Format */
            format?: ("digits" | "letters_digits" | "phone") | null;
        };
        /** Lock */
        Lock: {
            /** Reason */
            reason?: string | null;
            /** Data Already Seen */
            data_already_seen: boolean;
        };
        /** Logbook */
        Logbook: {
            /** Items */
            items: components["schemas"]["ActionShown"][];
            /** Next */
            next: string | null;
        };
        /** LoginRecord */
        LoginRecord: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** User Id */
            user_id: string | null;
            /** Typed Email */
            typed_email: string | null;
            /** Full Name */
            full_name: string | null;
            /** Result */
            result: string;
            /** Address */
            address: string | null;
            /** User Agent */
            user_agent: string | null;
            /** Last Seen At */
            last_seen_at?: string | null;
        };
        /** LoginRecords */
        LoginRecords: {
            /** Items */
            items: components["schemas"]["LoginRecord"][];
            /** Next */
            next: string | null;
        };
        /** Looked */
        Looked: {
            /**
             * Target Kind
             * @enum {string}
             */
            target_kind: "section" | "component";
            /**
             * Target Id
             * Format: uuid
             */
            target_id: string;
        };
        /** LossShown */
        LossShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Part */
            part: string;
            /** Marks */
            marks: number;
            /** Reason */
            reason: string;
            /** Place */
            place: string;
            /** Page */
            page: number | null;
            /** Issue Id */
            issue_id: string | null;
            /** Settled */
            settled: boolean;
        };
        /** MarkShown */
        MarkShown: {
            /**
             * Target Kind
             * @enum {string}
             */
            target_kind: "section" | "component";
            /**
             * Target Id
             * Format: uuid
             */
            target_id: string;
            /** Document Id */
            document_id: string | null;
            /** Name */
            name: string;
            /**
             * Cause Id
             * Format: uuid
             */
            cause_id: string;
            /** Cause Name */
            cause_name: string;
        };
        /** Me */
        Me: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Full Name */
            full_name: string;
            /** Email */
            email: string;
            /** Locale */
            locale: string;
            /** Is Admin */
            is_admin: boolean;
            /** Is Owner */
            is_owner: boolean;
            /** Two Step On */
            two_step_on: boolean;
            /** Hq Open */
            hq_open: boolean;
        };
        /** MediaAnswer */
        MediaAnswer: {
            /** Question Key */
            question_key: string;
            /** Sha256 */
            sha256: string;
            /**
             * State
             * @enum {string}
             */
            state: "needed" | "checking" | "arrived" | "refused";
            /** Reason */
            reason: string | null;
            upload: components["schemas"]["Upload"] | null;
            /** Complete */
            complete: boolean;
        };
        /** MediaLink */
        MediaLink: {
            /**
             * Media Id
             * Format: uuid
             */
            media_id: string;
            /** Question Key */
            question_key: string;
            /** Url */
            url: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
        };
        /** MediaName */
        MediaName: {
            /**
             * Record Id
             * Format: uuid
             */
            record_id: string;
            /** Record Sha256 */
            record_sha256: string;
            /** Question Key */
            question_key: string;
            /** Sha256 */
            sha256: string;
        };
        /** MediaOpened */
        MediaOpened: {
            /** Url */
            url: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
        };
        /** MediaShown */
        MediaShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Question Key */
            question_key: string;
            /** Identifying */
            identifying: boolean;
            /**
             * State
             * @enum {string}
             */
            state: "needed" | "checking" | "arrived" | "refused";
            /** Reason */
            reason: string | null;
            /** Row */
            row: number | null;
        };
        /** MediaStanding */
        MediaStanding: {
            /** Question Key */
            question_key: string;
            /** Sha256 */
            sha256: string;
            /**
             * State
             * @enum {string}
             */
            state: "needed" | "checking" | "arrived" | "refused";
            /** Reason */
            reason: string | null;
        };
        /** Message */
        Message: {
            /** Message */
            message: string;
        };
        /** MethodShown */
        MethodShown: {
            /** Key */
            key: string;
            /** Name */
            name: string;
            /** Does */
            does: string;
            /** Assumes */
            assumes: string[];
            /** Backup */
            backup: string | null;
            /** Roles */
            roles: components["schemas"]["RoleNeeded"][];
            /** Asks Groups */
            asks_groups: boolean;
        };
        /** Missing */
        Missing: {
            /**
             * Lost
             * @default {}
             */
            lost: {
                [key: string]: number;
            };
            /**
             * Notes
             * @default []
             */
            notes: string[];
        };
        /** MissionShown */
        MissionShown: {
            /** Finished At */
            finished_at: string | null;
            /** Missing */
            missing: ("not_exported" | "being_made" | "not_made" | "checks_failed" | "text_changed") | null;
            /** Checks */
            checks: number;
        };
        /** Move */
        Move: {
            /** After */
            after?: string | null;
        };
        /**
         * MyAi
         * @description What one researcher may know: whether the AI can be asked now, and how much is left.
         */
        MyAi: {
            /** Ready */
            ready: boolean;
            /** Used Percent */
            used_percent: number;
        };
        /** NewAnnouncement */
        NewAnnouncement: {
            /** Code */
            code: string;
            /** Text */
            text: string;
        };
        /** NewComment */
        NewComment: {
            /** Comment */
            comment: string;
            /** Section Id */
            section_id?: string | null;
            /** Received On */
            received_on?: string | null;
        };
        /** NewComments */
        NewComments: {
            /** Items */
            items: components["schemas"]["NewComment"][];
        };
        /** NewComponent */
        NewComponent: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "title" | "abstract" | "background" | "problem_statement" | "objective" | "question" | "hypothesis" | "significance" | "scope" | "limitation" | "theoretical_framework" | "conceptual_framework" | "literature_theme" | "research_gap" | "design" | "study_area" | "population" | "sampling" | "sample_size" | "data_source" | "collection_method" | "instrument_note" | "variable" | "analysis_note" | "ethics" | "finding" | "discussion" | "conclusion" | "recommendation";
            /** Content */
            content: string;
            /** Label */
            label?: string | null;
            /** Details */
            details?: {
                [key: string]: unknown;
            };
            /** Section Id */
            section_id?: string | null;
        };
        /** NewDocument */
        NewDocument: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "proposal" | "dissertation" | "chapter_set" | "manuscript" | "other";
            /** Title */
            title: string;
            /** File Id */
            file_id?: string | null;
        };
        /** NewFile */
        NewFile: {
            /** Name */
            name: string;
            /**
             * Type
             * @enum {string}
             */
            type: "docx" | "pdf";
            /** Bytes */
            bytes: number;
            /** Sha256 */
            sha256: string;
        };
        /** NewInstrument */
        NewInstrument: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "questionnaire" | "observation_checklist" | "record_extraction" | "interview_guide" | "focus_group_guide";
            /** Title */
            title: string;
            /**
             * Starter
             * @default false
             */
            starter: boolean;
        };
        /** NewLink */
        NewLink: {
            /**
             * From Id
             * Format: uuid
             */
            from_id: string;
            /**
             * To Id
             * Format: uuid
             */
            to_id: string;
            /**
             * Relation
             * @enum {string}
             */
            relation: "supports" | "answers" | "tests" | "measures" | "uses" | "addresses" | "contradicts" | "concludes";
        };
        /** NewOwnRule */
        NewOwnRule: {
            /** Value */
            value: unknown;
            /**
             * Applies To
             * @default all
             * @enum {string}
             */
            applies_to: "all" | "proposal" | "dissertation";
            /**
             * Reason
             * @default
             */
            reason: string;
        };
        /** NewProject */
        NewProject: {
            /** Title */
            title: string;
            /**
             * Starting Point
             * @enum {string}
             */
            starting_point: "topic" | "chapter_1" | "chapter_2" | "chapter_3" | "instrument" | "fieldwork" | "data_cleaning" | "quantitative" | "qualitative" | "chapter_4" | "chapter_5" | "assembly";
            /** Research Area */
            research_area?: string | null;
            /** Qualification Level */
            qualification_level?: ("certificate" | "diploma" | "undergraduate" | "masters" | "phd" | "independent") | null;
            /**
             * Language
             * @default en
             * @enum {string}
             */
            language: "en" | "sw";
        };
        /** NewReference */
        NewReference: {
            details: components["schemas"]["Details"];
            /**
             * Objective Ids
             * @default []
             */
            objective_ids: string[];
        };
        /** NewReview */
        NewReview: {
            /**
             * Decision
             * @enum {string}
             */
            decision: "accepted" | "flagged" | "set_aside";
            /** Reason */
            reason: string;
        };
        /** NewSchool */
        NewSchool: {
            /** Name */
            name: string;
            /** Short Name */
            short_name: string;
            /**
             * Country
             * @default TZ
             */
            country: string;
        };
        /** NewSection */
        NewSection: {
            /** After */
            after?: string | null;
            /** Heading */
            heading: string;
            /**
             * Level
             * @default 1
             */
            level: number;
        };
        /** NewVersion */
        NewVersion: {
            /** Label */
            label?: string | null;
        };
        /**
         * NoReply
         * @description A supplier that could not answer, so that nobody takes its silence for a no.
         */
        NoReply: {
            /**
             * Supplier
             * @enum {string}
             */
            supplier: "openalex" | "crossref" | "semantic_scholar";
            /**
             * Reason
             * @enum {string}
             */
            reason: "down" | "slow" | "busy" | "refused" | "unreadable";
        };
        /**
         * Notices
         * @description What everyone may see, also before signing in.
         */
        Notices: {
            /**
             * New Accounts
             * @enum {string}
             */
            new_accounts: "open" | "invitation" | "closed";
            /** Maintenance */
            maintenance: string;
            /**
             * World
             * @enum {string}
             */
            world: "full" | "light" | "still";
            /** Tips */
            tips: components["schemas"]["TipShown"][];
        };
        /** OlderScore */
        OlderScore: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Version */
            version: number;
            /** Score */
            score: number;
        };
        /** OneMean */
        OneMean: {
            /**
             * Confidence
             * @default 0.95
             */
            confidence: number;
            /** Design Effect */
            design_effect?: number | null;
            /** Cluster Size */
            cluster_size?: number | null;
            /** Cluster Likeness */
            cluster_likeness?: number | null;
            /**
             * Non Response
             * @default 0
             */
            non_response: number;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            method: "one_mean";
            /** Deviation */
            deviation: number;
            /** Margin */
            margin: number;
            /** Population */
            population?: number | null;
        };
        /** OneProportion */
        OneProportion: {
            /**
             * Confidence
             * @default 0.95
             */
            confidence: number;
            /** Design Effect */
            design_effect?: number | null;
            /** Cluster Size */
            cluster_size?: number | null;
            /** Cluster Likeness */
            cluster_likeness?: number | null;
            /**
             * Non Response
             * @default 0
             */
            non_response: number;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            method: "one_proportion";
            /** Expected */
            expected: number;
            /** Margin */
            margin: number;
            /** Population */
            population?: number | null;
        };
        /** OperationMap */
        OperationMap: {
            /** Components */
            components: components["schemas"]["ComponentShown"][];
            /** Links */
            links: components["schemas"]["modules__research__schemas__LinkShown"][];
            /** Gaps */
            gaps: components["schemas"]["Gap"][];
            /** Out Of Date */
            out_of_date: components["schemas"]["MarkShown"][];
        };
        /** OperatorName */
        OperatorName: {
            /** Name */
            name: string;
        };
        /** OperatorShown */
        OperatorShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Number */
            number: number;
            /** Name */
            name: string;
            /**
             * State
             * @enum {string}
             */
            state: "waiting" | "active" | "paused" | "stood_down";
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Joined At */
            joined_at: string | null;
            /** Stood Down At */
            stood_down_at: string | null;
            /** Late Until */
            late_until: string | null;
            /** Last Sent At */
            last_sent_at: string | null;
            /** Forms */
            forms: components["schemas"]["FormOfOperator"][];
        };
        /** Operators */
        Operators: {
            /** Items */
            items: components["schemas"]["OperatorShown"][];
        };
        /** Orders */
        Orders: {
            /** Items */
            items: components["schemas"]["CommentShown"][];
        };
        /** Paragraph */
        Paragraph: {
            /** Page */
            page?: number | null;
            /**
             * Sideways
             * @default false
             */
            sideways: boolean;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "paragraph";
            /** Runs */
            runs: components["schemas"]["Run"][];
            /**
             * Layout
             * @default normal
             * @enum {string}
             */
            layout: "normal" | "centre" | "left" | "hanging";
            /** Marker */
            marker?: string | null;
        };
        /** PartShown */
        PartShown: {
            /** Part */
            part: string;
            /** Marks */
            marks: number;
            /** Awarded */
            awarded: number;
            /** Losses */
            losses: components["schemas"]["LossShown"][];
        };
        /** PasswordOnly */
        PasswordOnly: {
            /** Password */
            password: string;
        };
        /** Pasted */
        Pasted: {
            /** Text */
            text: string;
        };
        /** PersonLine */
        PersonLine: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "person" | "operator";
            study?: components["schemas"]["StudyOf"] | null;
            /** Full Name */
            full_name: string | null;
            /** Email */
            email: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "active" | "banned" | "removed" | "closed";
            /** Is Admin */
            is_admin: boolean;
            /** Is Owner */
            is_owner: boolean;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Last Seen At */
            last_seen_at?: string | null;
        };
        /** PersonLines */
        PersonLines: {
            /** Items */
            items: components["schemas"]["PersonLine"][];
            /** Next */
            next: string | null;
        };
        /** PersonShown */
        PersonShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "person" | "operator";
            study?: components["schemas"]["StudyOf"] | null;
            /** Full Name */
            full_name: string | null;
            /** Email */
            email: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "active" | "banned" | "removed" | "closed";
            /** Is Admin */
            is_admin: boolean;
            /** Is Owner */
            is_owner: boolean;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Last Seen At */
            last_seen_at?: string | null;
            /** Email Verified At */
            email_verified_at: string | null;
            /** Two Step On */
            two_step_on: boolean;
            /** Open Sessions */
            open_sessions: number;
            /** Phones */
            phones: number;
            /** Banned At */
            banned_at: string | null;
            /** Ban Reason */
            ban_reason: string | null;
            /** Ban Reason Shown */
            ban_reason_shown: boolean;
            /** Removed At */
            removed_at: string | null;
            /** Gone At */
            gone_at: string | null;
        };
        /** PhoneForm */
        PhoneForm: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Instrument Id
             * Format: uuid
             */
            instrument_id: string;
            /** Title */
            title: string;
            /** Kind */
            kind: string;
            /** Number */
            number: number;
            /** Checksum */
            checksum: string;
            /** Target */
            target: number | null;
            /** Open */
            open: boolean;
        };
        /** PhoneFormShown */
        PhoneFormShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Instrument Id
             * Format: uuid
             */
            instrument_id: string;
            /** Title */
            title: string;
            /** Kind */
            kind: string;
            /** Number */
            number: number;
            /** Checksum */
            checksum: string;
            /** Target */
            target: number | null;
            /** Open */
            open: boolean;
            /** Definition */
            definition: {
                [key: string]: unknown;
            };
        };
        /** PhoneShown */
        PhoneShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Platform
             * @enum {string}
             */
            platform: "android" | "ios";
            /** App Version */
            app_version: string | null;
            /**
             * Joined At
             * Format: date-time
             */
            joined_at: string;
            /**
             * Last Seen At
             * Format: date-time
             */
            last_seen_at: string;
            /** Cut Off At */
            cut_off_at: string | null;
            /** Late Until */
            late_until: string | null;
        };
        /** Phones */
        Phones: {
            /** Items */
            items: components["schemas"]["PhoneShown"][];
        };
        /** PlanChangeShown */
        PlanChangeShown: {
            /** From Number */
            from_number: number;
            /** To Number */
            to_number: number;
            /** Reason */
            reason: string;
            /** Data Already Seen */
            data_already_seen: boolean;
            /** Changes */
            changes: string[];
            /**
             * Made At
             * Format: date-time
             */
            made_at: string;
        };
        /** PlanLine */
        PlanLine: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Number */
            number: number;
            /**
             * Status
             * @enum {string}
             */
            status: "draft" | "locked";
            /** Locked At */
            locked_at: string | null;
            /** Replaced */
            replaced: boolean;
            /** Made After Data */
            made_after_data: boolean;
        };
        /** PlanShown */
        PlanShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Number */
            number: number;
            /**
             * Status
             * @enum {string}
             */
            status: "draft" | "locked";
            /** Locked At */
            locked_at: string | null;
            /** Replaced */
            replaced: boolean;
            /** Made After Data */
            made_after_data: boolean;
            /** Row Version */
            row_version: number;
            /** Significance Level */
            significance_level: number;
            /** Primary Outcome Id */
            primary_outcome_id: string | null;
            /** Subgroups */
            subgroups: string[];
            /** Missing Data Approach */
            missing_data_approach: string | null;
            /** Checksum */
            checksum: string | null;
            /** Steps */
            steps: components["schemas"]["StepShown"][];
            /**
             * Problems
             * @default []
             */
            problems: string[];
            /**
             * Out Of Date
             * @default []
             */
            out_of_date: string[];
        };
        /** PlanText */
        PlanText: {
            /**
             * Significance Level
             * @default 0.05
             */
            significance_level: number;
            /** Primary Outcome Id */
            primary_outcome_id?: string | null;
            /**
             * Subgroups
             * @default []
             */
            subgroups: string[];
            /** Missing Data Approach */
            missing_data_approach?: string | null;
        };
        /** Plans */
        Plans: {
            /** Plans */
            plans: components["schemas"]["PlanLine"][];
            /** Changes */
            changes: components["schemas"]["PlanChangeShown"][];
            /** Data Seen */
            data_seen: boolean;
        };
        /** ProjectList */
        ProjectList: {
            /** Items */
            items: components["schemas"]["ProjectShown"][];
            /** Next */
            next: string | null;
        };
        /** ProjectShown */
        ProjectShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Title */
            title: string;
            /**
             * Starting Point
             * @enum {string}
             */
            starting_point: "topic" | "chapter_1" | "chapter_2" | "chapter_3" | "instrument" | "fieldwork" | "data_cleaning" | "quantitative" | "qualitative" | "chapter_4" | "chapter_5" | "assembly";
            /** Research Area */
            research_area: string | null;
            /** Status */
            status: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Row Version */
            row_version: number;
        };
        /** ProposalLine */
        ProposalLine: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Kind */
            kind: string;
            /**
             * Origin
             * @enum {string}
             */
            origin: "ai" | "rule" | "researcher";
            /**
             * Status
             * @enum {string}
             */
            status: "preparing" | "ready" | "applied" | "rejected" | "failed" | "out_of_date";
            /** Issue Id */
            issue_id: string | null;
            /** Feedback Item Id */
            feedback_item_id: string | null;
            /** Undoes Proposal Id */
            undoes_proposal_id: string | null;
            /** Problem */
            problem: string;
            /** Solution */
            solution: string | null;
            /** Decided At */
            decided_at: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Can Undo
             * @default false
             */
            can_undo: boolean;
        };
        /** ProposalList */
        ProposalList: {
            /** Items */
            items: components["schemas"]["ProposalLine"][];
        };
        /** ProposalShown */
        ProposalShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Kind */
            kind: string;
            /**
             * Origin
             * @enum {string}
             */
            origin: "ai" | "rule" | "researcher";
            /**
             * Status
             * @enum {string}
             */
            status: "preparing" | "ready" | "applied" | "rejected" | "failed" | "out_of_date";
            /** Issue Id */
            issue_id: string | null;
            /** Feedback Item Id */
            feedback_item_id: string | null;
            /** Undoes Proposal Id */
            undoes_proposal_id: string | null;
            /** Problem */
            problem: string;
            /** Solution */
            solution: string | null;
            /** Decided At */
            decided_at: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Can Undo
             * @default false
             */
            can_undo: boolean;
            /** Rationale */
            rationale: string | null;
            /** Remaining Weakness */
            remaining_weakness: string | null;
            /** Alternatives */
            alternatives: string[];
            /** Reject Reason */
            reject_reason: string | null;
            /** Error */
            error?: string | null;
            /** Document Id */
            document_id?: string | null;
            /** Changes */
            changes: components["schemas"]["ChangeShown"][];
        };
        /** PublishRules */
        PublishRules: {
            /** Code */
            code: string;
            /**
             * Draft Id
             * Format: uuid
             */
            draft_id: string;
        };
        /** PublishedLine */
        PublishedLine: {
            /** Number */
            number: number;
            /**
             * Published At
             * Format: date-time
             */
            published_at: string;
            /** Retired At */
            retired_at: string | null;
            /** Checksum */
            checksum: string;
        };
        /** PublishedShown */
        PublishedShown: {
            /** Number */
            number: number;
            /**
             * Published At
             * Format: date-time
             */
            published_at: string;
            /** Retired At */
            retired_at: string | null;
            /** Checksum */
            checksum: string;
            definition: components["schemas"]["FormDefinition"];
            /** Serves */
            serves: {
                [key: string]: string[];
            };
        };
        /** PublishedVersion */
        PublishedVersion: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Version */
            version: string;
            /**
             * Published At
             * Format: date-time
             */
            published_at: string;
        };
        /** Question */
        Question: {
            /** Variables */
            variables: components["schemas"]["StepVariableIn"][];
            /** Groups */
            groups?: number | null;
        };
        /** Recheck */
        Recheck: {
            /**
             * Status
             * @enum {string}
             */
            status: "checking" | "done" | "failed";
            /** Gone */
            gone?: boolean | null;
            /**
             * Why
             * @default
             */
            why: string;
        };
        /**
         * Recon
         * @description The research check of one document: how it goes, and the weak points.
         */
        Recon: {
            audit: components["schemas"]["AuditShown"] | null;
            /** Issues */
            issues: components["schemas"]["IssueShown"][];
        };
        /** RecordAnswer */
        RecordAnswer: {
            /** Id */
            id: string | null;
            /** Sha256 */
            sha256: string | null;
            /** Complete */
            complete: boolean;
            /** Media */
            media: components["schemas"]["MediaStanding"][];
            /**
             * Status
             * @enum {string}
             */
            status: "accepted" | "already_saved" | "conflict" | "refused" | "try_again";
            /** Reason */
            reason?: ("damaged" | "too_large" | "unknown_form" | "id_taken") | null;
            /**
             * Marked
             * @default false
             */
            marked: boolean;
        };
        /** RecordExportList */
        RecordExportList: {
            /** Items */
            items: components["schemas"]["RecordExportShown"][];
        };
        /** RecordExportShown */
        RecordExportShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Form
             * Format: uuid
             */
            form: string;
            /**
             * Format
             * @enum {string}
             */
            format: "csv" | "xlsx";
            /** States */
            states: ("new" | "review" | "conflict" | "accepted" | "flagged" | "set_aside")[];
            /** Refusals */
            refusals: boolean;
            /**
             * Choices
             * @enum {string}
             */
            choices: "values" | "labels";
            /** Language */
            language: string | null;
            /** Identifying */
            identifying: boolean;
            /** Left Out */
            left_out: number;
            /**
             * Status
             * @enum {string}
             */
            status: "preparing" | "ready" | "failed";
            /** Error */
            error: string | null;
            /** Records */
            records: number | null;
            /** Incomplete */
            incomplete: number | null;
            /** Refusals Left Out */
            refusals_left_out: number | null;
            /** Cut */
            cut: number | null;
            /** Bytes */
            bytes: number | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** RecordLine */
        RecordLine: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Copy Of */
            copy_of: string | null;
            /**
             * Instrument Id
             * Format: uuid
             */
            instrument_id: string;
            /** Number */
            number: number;
            /**
             * Operator Id
             * Format: uuid
             */
            operator_id: string;
            /** Record Number */
            record_number: string | null;
            /** Same Number */
            same_number: boolean;
            /** Consent */
            consent: boolean | null;
            /**
             * State
             * @enum {string}
             */
            state: "new" | "review" | "conflict" | "accepted" | "flagged" | "set_aside";
            /** Late */
            late: boolean;
            /** Faults */
            faults: number;
            /** Started At */
            started_at: string | null;
            /** Completed At */
            completed_at: string | null;
            /**
             * Received At
             * Format: date-time
             */
            received_at: string;
        };
        /** RecordName */
        RecordName: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Sha256 */
            sha256: string;
        };
        /** RecordShown */
        RecordShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Copy Of */
            copy_of: string | null;
            /**
             * Instrument Id
             * Format: uuid
             */
            instrument_id: string;
            /** Number */
            number: number;
            /**
             * Operator Id
             * Format: uuid
             */
            operator_id: string;
            /** Record Number */
            record_number: string | null;
            /** Same Number */
            same_number: boolean;
            /** Consent */
            consent: boolean | null;
            /**
             * State
             * @enum {string}
             */
            state: "new" | "review" | "conflict" | "accepted" | "flagged" | "set_aside";
            /** Late */
            late: boolean;
            /** Faults */
            faults: number;
            /** Started At */
            started_at: string | null;
            /** Completed At */
            completed_at: string | null;
            /**
             * Received At
             * Format: date-time
             */
            received_at: string;
            /** App Version */
            app_version: string | null;
            /** Answers */
            answers: {
                [key: string]: unknown;
            };
            /** Closed */
            closed: string[];
            /** Fault List */
            fault_list: components["schemas"]["Fault"][];
            /** Media */
            media: components["schemas"]["MediaShown"][];
            /** Reviews */
            reviews: components["schemas"]["ReviewShown"][];
            /** Copies */
            copies: string[];
            /** Same Number Ids */
            same_number_ids: string[];
        };
        /** Records */
        Records: {
            /** Items */
            items: components["schemas"]["RecordLine"][];
            /** Next */
            next: string | null;
        };
        /** RecoveryCodes */
        RecoveryCodes: {
            /**
             * Codes
             * @description Shown once. Each code works once.
             */
            codes: string[];
        };
        /** ReferenceShown */
        ReferenceShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Row Version */
            row_version: number;
            details: components["schemas"]["Details"];
            /** Region */
            region: ("global" | "africa" | "east_africa" | "tanzania") | null;
            /**
             * Verification
             * @enum {string}
             */
            verification: "verified" | "different" | "not_found" | "user_provided" | "unverified";
            /**
             * Access Level
             * @enum {string}
             */
            access_level: "metadata" | "abstract" | "full_text";
            /** File Id */
            file_id: string | null;
            /** Objective Ids */
            objective_ids: string[];
            /** Checking */
            checking: ("checking" | "failed") | null;
            /** Checked At */
            checked_at: string | null;
            /** Explanation */
            explanation: string | null;
            /** Differences */
            differences: components["schemas"]["Difference"][];
            /** Missing */
            missing: components["schemas"]["NoReply"][];
            /** Retracted */
            retracted: boolean | null;
            real: components["schemas"]["Details"] | null;
            /** Abstract */
            abstract: string | null;
            /** Open Copy */
            open_copy: string | null;
        };
        /** ReferenceText */
        ReferenceText: {
            details: components["schemas"]["Details"];
            /**
             * Objective Ids
             * @default []
             */
            objective_ids: string[];
            /** Region */
            region?: ("global" | "africa" | "east_africa" | "tanzania") | null;
        };
        /** Rejected */
        Rejected: {
            /**
             * Reason
             * @default
             */
            reason: string;
        };
        /** Remove */
        Remove: {
            /** Code */
            code: string;
            /** Full Name */
            full_name: string;
            /** Reason */
            reason: string;
        };
        /** RequestList */
        RequestList: {
            /** Items */
            items: components["schemas"]["RequestShown"][];
        };
        /** RequestShown */
        RequestShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * User Id
             * Format: uuid
             */
            user_id: string;
            /** Full Name */
            full_name?: string | null;
            /** Message */
            message: string;
            /** Answer */
            answer: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "open" | "closed";
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** ResponseList */
        ResponseList: {
            /** Items */
            items: components["schemas"]["ResponseShown"][];
        };
        /**
         * ResponseShown
         * @description The response table, and the copy of the document with the changes in colour.
         */
        ResponseShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Document Id
             * Format: uuid
             */
            document_id: string;
            /** Version */
            version: number;
            /**
             * Status
             * @enum {string}
             */
            status: "preparing" | "ready" | "failed";
            /** Error */
            error: string | null;
            /** Comments */
            comments: number;
            /** Open */
            open: number;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** ReviewShown */
        ReviewShown: {
            /**
             * Decision
             * @enum {string}
             */
            decision: "accepted" | "flagged" | "set_aside";
            /** Reason */
            reason: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** RoleNeeded */
        RoleNeeded: {
            /**
             * Role
             * @enum {string}
             */
            role: "outcome" | "exposure" | "covariate" | "group" | "time" | "event";
            /** Least */
            least: number;
            /** Most */
            most: number;
        };
        /** RuleBook */
        RuleBook: {
            school: components["schemas"]["SchoolShown"] | null;
            /** Version */
            version: string | null;
            /** Rules */
            rules: components["schemas"]["WrittenRule"][];
            draft: components["schemas"]["DraftShown"] | null;
            /** Versions */
            versions: components["schemas"]["PublishedVersion"][];
            /** Projects */
            projects: number;
        };
        /** RuleBookLine */
        RuleBookLine: {
            school: components["schemas"]["SchoolShown"] | null;
            /** Version */
            version: string | null;
            /** Published At */
            published_at: string | null;
            /** Has Draft */
            has_draft: boolean;
        };
        /** RuleBookList */
        RuleBookList: {
            /** Items */
            items: components["schemas"]["RuleBookLine"][];
        };
        /** RuleChange */
        RuleChange: {
            /** Key */
            key: string;
            /** Applies To */
            applies_to: string;
            old: components["schemas"]["WrittenRule"] | null;
            new: components["schemas"]["WrittenRule"] | null;
        };
        /**
         * RuleShown
         * @description One rule in force, where it comes from, and what it took the place of.
         */
        RuleShown: {
            /** Key */
            key: string;
            /** Category */
            category: string;
            /** Value */
            value: unknown;
            /**
             * Source
             * @enum {string}
             */
            source: "common" | "school" | "own";
            /** Source Url */
            source_url?: string | null;
            /** Source Page */
            source_page?: string | null;
            /** Source Words */
            source_words?: string | null;
            /** Document Year */
            document_year?: number | null;
            /** Checked On */
            checked_on?: string | null;
            /** Reason */
            reason?: string | null;
            replaces?: components["schemas"]["RuleShown"] | null;
        };
        /** RulesShown */
        RulesShown: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "proposal" | "dissertation";
            /** Level */
            level: ("certificate" | "diploma" | "undergraduate" | "masters" | "phd" | "independent") | null;
            school: components["schemas"]["SchoolShown"] | null;
            /** Rules */
            rules: components["schemas"]["RuleShown"][];
            /** Newer Rules */
            newer_rules: boolean;
        };
        /** Run */
        Run: {
            /** Text */
            text: string;
            /**
             * Bold
             * @default false
             */
            bold: boolean;
            /**
             * Italic
             * @default false
             */
            italic: boolean;
            /**
             * Underline
             * @default false
             */
            underline: boolean;
            /**
             * Raised
             * @default false
             */
            raised: boolean;
            /**
             * Lowered
             * @default false
             */
            lowered: boolean;
            /**
             * Unsure
             * @default false
             */
            unsure: boolean;
            cite?: components["schemas"]["Cite"] | null;
        };
        /** SampleSizeAsked */
        SampleSizeAsked: {
            /** Ask */
            ask: components["schemas"]["OneProportion"] | components["schemas"]["OneMean"] | components["schemas"]["TwoProportions"] | components["schemas"]["TwoMeans"] | components["schemas"]["CaseControl"] | components["schemas"]["Cohort"] | components["schemas"]["Survival"];
        };
        /** SampleSizeKept */
        SampleSizeKept: {
            /** Ask */
            ask: components["schemas"]["OneProportion"] | components["schemas"]["OneMean"] | components["schemas"]["TwoProportions"] | components["schemas"]["TwoMeans"] | components["schemas"]["CaseControl"] | components["schemas"]["Cohort"] | components["schemas"]["Survival"];
            /** Source */
            source: string;
            /** Reference Id */
            reference_id?: string | null;
            /**
             * Reasons
             * @default {}
             */
            reasons: {
                [key: string]: string;
            };
        };
        /** SampleSizeShown */
        SampleSizeShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Made At
             * Format: date-time
             */
            made_at: string;
            /** Asked */
            asked: {
                [key: string]: unknown;
            };
            calculation: components["schemas"]["Calculation"];
            /** Source */
            source: string;
            /** Reference Id */
            reference_id: string | null;
        };
        /** SampleSizes */
        SampleSizes: {
            /** Items */
            items: components["schemas"]["SampleSizeShown"][];
            /** Saturation */
            saturation: components["schemas"]["Saturation"][];
        };
        /**
         * Saturation
         * @description What studies found, for interviews and group talks. It is guidance and not a formula.
         */
        Saturation: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "interviews" | "focus_groups";
            /** Least */
            least: number;
            /** Most */
            most: number;
            /**
             * Advice
             * @default These numbers come from studies of people who are much alike, with a narrow aim. Plan for more if yours differ, or for each group that you want to compare. Stop when new talks bring no new ideas, and write down how you saw that.
             */
            advice: string;
            /**
             * Source
             * @default Hennink, M., & Kaiser, B. N. (2022). Sample sizes for saturation in qualitative research: A systematic review of empirical tests. Social Science & Medicine, 292, 114523.
             */
            source: string;
            /**
             * Doi
             * @default 10.1016/j.socscimed.2021.114523
             */
            doi: string;
        };
        /** SaveDraft */
        SaveDraft: {
            /** Rules */
            rules: components["schemas"]["WrittenRule"][];
            /** Replaces */
            replaces?: string | null;
        };
        /**
         * SavedFigure
         * @description A figure whose picture is in the file store.
         */
        SavedFigure: {
            /** Page */
            page?: number | null;
            /**
             * Sideways
             * @default false
             */
            sideways: boolean;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "figure";
            /** Caption */
            caption?: string | null;
            /**
             * Picture
             * Format: uuid
             */
            picture: string;
            /** Width Cm */
            width_cm: number;
        };
        /** SavedSection */
        SavedSection: {
            /**
             * Section Id
             * Format: uuid
             */
            section_id: string;
            /** Heading */
            heading: string;
            /** Level */
            level: number;
            /**
             * Part
             * @enum {string}
             */
            part: "front" | "body";
            /** Blocks */
            blocks: (components["schemas"]["Paragraph"] | components["schemas"]["Table"] | components["schemas"]["SavedFigure"] | components["schemas"]["Contents"])[];
        };
        /** SchoolList */
        SchoolList: {
            /** Items */
            items: components["schemas"]["SchoolShown"][];
        };
        /** SchoolShown */
        SchoolShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Short Name */
            short_name: string;
        };
        /** ScoreShown */
        ScoreShown: {
            /**
             * Label
             * @default Practice score, not a university mark
             * @constant
             */
            label: "Practice score, not a university mark";
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Version */
            version: number;
            /** Score */
            score: number;
            /** Awarded */
            awarded: number;
            /** Available */
            available: number;
            /** Parts */
            parts: components["schemas"]["PartShown"][];
            /** Not Counted */
            not_counted: string[];
            /** Fix First */
            fix_first: components["schemas"]["LossShown"][];
            /** Sheet Of */
            sheet_of: string | null;
            /** Changed Since */
            changed_since: boolean;
        };
        /** Search */
        Search: {
            /** About */
            about: string;
        };
        /**
         * SectionCites
         * @description Every citation of one section, in order, as the person has it on the screen now.
         */
        SectionCites: {
            /** Cites */
            cites: components["schemas"]["Cite"][];
        };
        /**
         * SectionLine
         * @description A section in the list of contents, without its text.
         */
        SectionLine: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Heading */
            heading: string;
            /** Level */
            level: number;
            /**
             * Part
             * @enum {string}
             */
            part: "front" | "body";
            /** Source Page */
            source_page: number | null;
            /** Unsure */
            unsure: boolean;
            /** Row Version */
            row_version: number;
        };
        /** SectionShown */
        SectionShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Heading */
            heading: string;
            /** Level */
            level: number;
            /**
             * Part
             * @enum {string}
             */
            part: "front" | "body";
            /** Source Page */
            source_page: number | null;
            /** Unsure */
            unsure: boolean;
            /** Row Version */
            row_version: number;
            /** Blocks */
            blocks: (components["schemas"]["Paragraph"] | components["schemas"]["Table"] | components["schemas"]["SavedFigure"] | components["schemas"]["Contents"])[];
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** SectionText */
        SectionText: {
            /** Heading */
            heading: string;
            /** Level */
            level: number;
            /** Blocks */
            blocks: (components["schemas"]["Paragraph"] | components["schemas"]["Table"] | components["schemas"]["SavedFigure"] | components["schemas"]["Contents"])[];
        };
        /** SendingLimits */
        SendingLimits: {
            /** Records */
            records: number;
            /** Record Bytes */
            record_bytes: number;
            /** Batch Bytes */
            batch_bytes: number;
            /** Media Bytes */
            media_bytes: number;
            /** Group Rows */
            group_rows: number;
            /** Group Answers */
            group_answers: number;
            /** Record Files */
            record_files: number;
        };
        /** SentRecord */
        SentRecord: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Sha256 */
            sha256: string;
            /** Text */
            text: string;
        };
        /** Separated */
        Separated: {
            /** Comments */
            comments: string[];
        };
        /**
         * Service
         * @description Private to each person. It is never in an exported file.
         */
        Service: {
            /** Finished */
            finished: number;
            /** Rank */
            rank: string;
            /** Next Rank */
            next_rank: string | null;
            /** Next At */
            next_at: number | null;
        };
        /** SetAdmin */
        SetAdmin: {
            /** Code */
            code: string;
            /** Admin */
            admin: boolean;
        };
        /** SetSwitch */
        SetSwitch: {
            /** Code */
            code: string;
            /** Value */
            value: string | boolean;
        };
        /** SignInBody */
        SignInBody: {
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Password */
            password: string;
        };
        /** SignInResult */
        SignInResult: {
            me: components["schemas"]["Me"] | null;
        };
        /** SignUp */
        SignUp: {
            /** Full Name */
            full_name: string;
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Password */
            password: string;
            /**
             * Locale
             * @default en
             * @enum {string}
             */
            locale: "en" | "sw";
        };
        /** SourceSays */
        SourceSays: {
            /**
             * Reference Id
             * Format: uuid
             */
            reference_id: string;
            /** Title */
            title: string;
            /** Verdict */
            verdict: ("supported" | "partly_supported" | "not_supported" | "no_full_text") | null;
            /** Explanation */
            explanation: string | null;
            /** Passage */
            passage: string | null;
            /** Page */
            page: string | null;
            /** Read From */
            read_from: ("abstract" | "full_text") | null;
            /** Warning */
            warning: string | null;
        };
        /**
         * Split
         * @description A paragraph that is really a heading. What follows it becomes the new section.
         */
        Split: {
            /** At */
            at: number;
            /** Level */
            level: number;
        };
        /** StandingLine */
        StandingLine: {
            /** Id */
            id: string | null;
            /** Sha256 */
            sha256: string | null;
            /** Complete */
            complete: boolean;
            /** Media */
            media: components["schemas"]["MediaStanding"][];
            /** Saved */
            saved: boolean;
        };
        /** Standings */
        Standings: {
            /** Results */
            results: components["schemas"]["StandingLine"][];
        };
        /** Step */
        Step: {
            /** What */
            what: string;
            /** Working */
            working: string;
            /** Result */
            result: number;
        };
        /** StepShown */
        StepShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Row Version */
            row_version: number;
            /** Position */
            position: number;
            /**
             * Objective Id
             * Format: uuid
             */
            objective_id: string;
            /** Question Id */
            question_id: string | null;
            /** Hypothesis Id */
            hypothesis_id: string | null;
            /** Method */
            method: string;
            /** Method Name */
            method_name: string;
            /** Backup Method */
            backup_method: string | null;
            /** Backup Name */
            backup_name: string | null;
            /** Groups */
            groups: number | null;
            /** Assumptions */
            assumptions: string[];
            /** Rationale */
            rationale: string;
            /** Is Exploratory */
            is_exploratory: boolean;
            /** Variables */
            variables: components["schemas"]["StepVariableShown"][];
            /**
             * Problems
             * @default []
             */
            problems: string[];
        };
        /** StepText */
        StepText: {
            /**
             * Objective Id
             * Format: uuid
             */
            objective_id: string;
            /** Question Id */
            question_id?: string | null;
            /** Hypothesis Id */
            hypothesis_id?: string | null;
            /** Method */
            method: string;
            /** Backup Method */
            backup_method?: string | null;
            /** Groups */
            groups?: number | null;
            /** Rationale */
            rationale: string;
            /**
             * Variables
             * @default []
             */
            variables: components["schemas"]["StepVariableIn"][];
        };
        /** StepVariableIn */
        StepVariableIn: {
            /**
             * Variable Id
             * Format: uuid
             */
            variable_id: string;
            /**
             * Role
             * @enum {string}
             */
            role: "outcome" | "exposure" | "covariate" | "group" | "time" | "event";
        };
        /** StepVariableShown */
        StepVariableShown: {
            /**
             * Variable Id
             * Format: uuid
             */
            variable_id: string;
            /** Name */
            name: string;
            /**
             * Role
             * @enum {string}
             */
            role: "outcome" | "exposure" | "covariate" | "group" | "time" | "event";
        };
        /**
         * StudyOf
         * @description The study that an operator collects data for.
         */
        StudyOf: {
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /** Title */
            title: string;
            /** Researcher Id */
            researcher_id: string | null;
            /** Researcher Name */
            researcher_name: string | null;
        };
        /**
         * Suggested
         * @description Nothing in `method` if the variables do not say enough yet.
         */
        Suggested: {
            /** Method */
            method: string | null;
            /** Method Name */
            method_name: string | null;
            /** Why */
            why: string;
            /** Backup Method */
            backup_method: string | null;
            /** Assumptions */
            assumptions: string[];
        };
        /** SumAdd */
        SumAdd: {
            /** Add */
            add: (components["schemas"]["SumNumber"] | components["schemas"]["SumToday"] | components["schemas"]["SumAnswer"] | components["schemas"]["SumCount"] | components["schemas"]["SumRows"] | components["schemas"]["SumRound"] | components["schemas"]["SumYears"] | components["schemas"]["SumAdd"] | components["schemas"]["SumSubtract"] | components["schemas"]["SumMultiply"] | components["schemas"]["SumDivide"])[];
        };
        /** SumAnswer */
        SumAnswer: {
            /** Answer */
            answer: string;
        };
        /** SumCount */
        SumCount: {
            /** Count Of */
            count_of: string;
        };
        /** SumDivide */
        SumDivide: {
            /** Divide */
            divide: (components["schemas"]["SumNumber"] | components["schemas"]["SumToday"] | components["schemas"]["SumAnswer"] | components["schemas"]["SumCount"] | components["schemas"]["SumRows"] | components["schemas"]["SumRound"] | components["schemas"]["SumYears"] | components["schemas"]["SumAdd"] | components["schemas"]["SumSubtract"] | components["schemas"]["SumMultiply"] | components["schemas"]["SumDivide"])[];
        };
        /** SumMultiply */
        SumMultiply: {
            /** Multiply */
            multiply: (components["schemas"]["SumNumber"] | components["schemas"]["SumToday"] | components["schemas"]["SumAnswer"] | components["schemas"]["SumCount"] | components["schemas"]["SumRows"] | components["schemas"]["SumRound"] | components["schemas"]["SumYears"] | components["schemas"]["SumAdd"] | components["schemas"]["SumSubtract"] | components["schemas"]["SumMultiply"] | components["schemas"]["SumDivide"])[];
        };
        /** SumNumber */
        SumNumber: {
            /** Number */
            number: number;
        };
        /** SumRound */
        SumRound: {
            /** Round */
            round: [
                components["schemas"]["SumNumber"] | components["schemas"]["SumToday"] | components["schemas"]["SumAnswer"] | components["schemas"]["SumCount"] | components["schemas"]["SumRows"] | components["schemas"]["SumRound"] | components["schemas"]["SumYears"] | components["schemas"]["SumAdd"] | components["schemas"]["SumSubtract"] | components["schemas"]["SumMultiply"] | components["schemas"]["SumDivide"],
                number
            ];
        };
        /** SumRows */
        SumRows: {
            /** Sum Of */
            sum_of: [
                string,
                string
            ];
        };
        /** SumSubtract */
        SumSubtract: {
            /** Subtract */
            subtract: (components["schemas"]["SumNumber"] | components["schemas"]["SumToday"] | components["schemas"]["SumAnswer"] | components["schemas"]["SumCount"] | components["schemas"]["SumRows"] | components["schemas"]["SumRound"] | components["schemas"]["SumYears"] | components["schemas"]["SumAdd"] | components["schemas"]["SumSubtract"] | components["schemas"]["SumMultiply"] | components["schemas"]["SumDivide"])[];
        };
        /** SumToday */
        SumToday: {
            /**
             * Today
             * @constant
             */
            today: true;
        };
        /** SumYears */
        SumYears: {
            /** Years Between */
            years_between: [
                components["schemas"]["SumNumber"] | components["schemas"]["SumToday"] | components["schemas"]["SumAnswer"] | components["schemas"]["SumCount"] | components["schemas"]["SumRows"] | components["schemas"]["SumRound"] | components["schemas"]["SumYears"] | components["schemas"]["SumAdd"] | components["schemas"]["SumSubtract"] | components["schemas"]["SumMultiply"] | components["schemas"]["SumDivide"],
                components["schemas"]["SumNumber"] | components["schemas"]["SumToday"] | components["schemas"]["SumAnswer"] | components["schemas"]["SumCount"] | components["schemas"]["SumRows"] | components["schemas"]["SumRound"] | components["schemas"]["SumYears"] | components["schemas"]["SumAdd"] | components["schemas"]["SumSubtract"] | components["schemas"]["SumMultiply"] | components["schemas"]["SumDivide"]
            ];
        };
        /** Summary */
        Summary: {
            /** Researchers */
            researchers: number;
            /** Active This Week */
            active_this_week: number;
            /** Faults Today */
            faults_today: number;
            /** Stuck Jobs */
            stuck_jobs: number;
            /** Open Requests */
            open_requests: number;
            /** Ai Spent Usd */
            ai_spent_usd: number;
            /** Ai Near Limit */
            ai_near_limit: boolean;
            /** Ai Limit Usd */
            ai_limit_usd: number;
        };
        /** Survival */
        Survival: {
            /**
             * Confidence
             * @default 0.95
             */
            confidence: number;
            /** Design Effect */
            design_effect?: number | null;
            /** Cluster Size */
            cluster_size?: number | null;
            /** Cluster Likeness */
            cluster_likeness?: number | null;
            /**
             * Non Response
             * @default 0
             */
            non_response: number;
            /**
             * Power
             * @default 0.8
             */
            power: number;
            /**
             * Ratio
             * @default 1
             */
            ratio: number;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            method: "survival";
            /** Hazard Ratio */
            hazard_ratio: number;
            /** Event Part */
            event_part: number;
        };
        /**
         * Switches
         * @description The values here are the usual ones, used until HQ changes them.
         */
        Switches: {
            /**
             * New Accounts
             * @default open
             * @enum {string}
             */
            new_accounts: "open" | "invitation" | "closed";
            /**
             * Maintenance
             * @default
             */
            maintenance: string;
            /**
             * Imports
             * @default true
             */
            imports: boolean;
            /**
             * Exports
             * @default true
             */
            exports: boolean;
            /**
             * Ai
             * @default true
             */
            ai: boolean;
            /**
             * World
             * @default full
             * @enum {string}
             */
            world: "full" | "light" | "still";
        };
        /** Table */
        Table: {
            /** Page */
            page?: number | null;
            /**
             * Sideways
             * @default false
             */
            sideways: boolean;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "table";
            /** Caption */
            caption?: string | null;
            /** Rows */
            rows: components["schemas"]["Cell"][][];
            /** Columns */
            columns: number;
            /**
             * Header Rows
             * @default 1
             */
            header_rows: number;
        };
        /** TaskUse */
        TaskUse: {
            /** Usd */
            usd: number;
            /** Calls */
            calls: number;
            /** Task */
            task: string;
        };
        /** TipList */
        TipList: {
            /** Items */
            items: components["schemas"]["TipShown"][];
        };
        /** TipShown */
        TipShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Text En */
            text_en: string;
            /** Text Sw */
            text_sw: string | null;
            /** Position */
            position: number;
            /** Is On */
            is_on: boolean;
        };
        /** TipText */
        TipText: {
            /** Text En */
            text_en: string;
            /** Text Sw */
            text_sw?: string | null;
            /** Position */
            position: number;
            /**
             * Is On
             * @default true
             */
            is_on: boolean;
        };
        /** TokenAndPassword */
        TokenAndPassword: {
            /** Token */
            token: string;
            /** Password */
            password: string;
        };
        /** TwoMeans */
        TwoMeans: {
            /**
             * Confidence
             * @default 0.95
             */
            confidence: number;
            /** Design Effect */
            design_effect?: number | null;
            /** Cluster Size */
            cluster_size?: number | null;
            /** Cluster Likeness */
            cluster_likeness?: number | null;
            /**
             * Non Response
             * @default 0
             */
            non_response: number;
            /**
             * Power
             * @default 0.8
             */
            power: number;
            /**
             * Ratio
             * @default 1
             */
            ratio: number;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            method: "two_means";
            /** Difference */
            difference: number;
            /** First Deviation */
            first_deviation: number;
            /** Second Deviation */
            second_deviation: number;
        };
        /** TwoProportions */
        TwoProportions: {
            /**
             * Confidence
             * @default 0.95
             */
            confidence: number;
            /** Design Effect */
            design_effect?: number | null;
            /** Cluster Size */
            cluster_size?: number | null;
            /** Cluster Likeness */
            cluster_likeness?: number | null;
            /**
             * Non Response
             * @default 0
             */
            non_response: number;
            /**
             * Power
             * @default 0.8
             */
            power: number;
            /**
             * Ratio
             * @default 1
             */
            ratio: number;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            method: "two_proportions";
            /** First */
            first: number;
            /** Second */
            second: number;
        };
        /** TwoStepStart */
        TwoStepStart: {
            /** Secret */
            secret: string;
            /** Address */
            address: string;
        };
        /** Undo */
        Undo: {
            /**
             * Anyway
             * @default false
             */
            anyway: boolean;
        };
        /** Upload */
        Upload: {
            /** Url */
            url: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input?: unknown;
            /** Context */
            ctx?: Record<string, never>;
        };
        /** VersionList */
        VersionList: {
            /** Items */
            items: components["schemas"]["VersionShown"][];
        };
        /** VersionOpened */
        VersionOpened: {
            version: components["schemas"]["VersionShown"];
            /** Sections */
            sections: components["schemas"]["SavedSection"][];
        };
        /** VersionShown */
        VersionShown: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Number */
            number: number;
            /** Label */
            label: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** WhenAll */
        WhenAll: {
            /** All */
            all: (components["schemas"]["WhenAll"] | components["schemas"]["WhenAny"] | components["schemas"]["WhenNot"] | components["schemas"]["WhenAnswer"])[];
        };
        /** WhenAnswer */
        WhenAnswer: {
            /** Question */
            question: string;
            /**
             * Is
             * @enum {string}
             */
            is: "answered" | "not_answered" | "equals" | "not_equals" | "includes" | "above" | "at_least" | "below" | "at_most";
            /** Value */
            value?: boolean | number | string | null;
        };
        /** WhenAny */
        WhenAny: {
            /** Any */
            any: (components["schemas"]["WhenAll"] | components["schemas"]["WhenAny"] | components["schemas"]["WhenNot"] | components["schemas"]["WhenAnswer"])[];
        };
        /** WhenNot */
        WhenNot: {
            /** Not */
            not: components["schemas"]["WhenAll"] | components["schemas"]["WhenAny"] | components["schemas"]["WhenNot"] | components["schemas"]["WhenAnswer"];
        };
        /** WhoAmI */
        WhoAmI: {
            /**
             * Operator Id
             * Format: uuid
             */
            operator_id: string;
            /** Operator Name */
            operator_name: string;
            /** Study */
            study: string;
            /**
             * State
             * @enum {string}
             */
            state: "active" | "stopped";
            /** Send Until */
            send_until: string | null;
            /** Maintenance */
            maintenance: string;
            /** Forms */
            forms: components["schemas"]["PhoneForm"][];
            limits: components["schemas"]["SendingLimits"];
        };
        Words: string;
        /**
         * Work
         * @description A source as the suppliers know it.
         */
        Work: {
            /**
             * Type
             * @default article
             * @enum {string}
             */
            type: "article" | "book" | "chapter" | "thesis" | "report" | "web" | "conference" | "dataset" | "other";
            /** Title */
            title: string;
            /**
             * Authors
             * @default []
             */
            authors: components["schemas"]["Author"][];
            /**
             * Editors
             * @default []
             */
            editors: components["schemas"]["Author"][];
            /** Year */
            year?: number | null;
            /** Month */
            month?: number | null;
            /** Day */
            day?: number | null;
            /** Last Day */
            last_day?: number | null;
            /**
             * Venue
             * @default
             */
            venue: string;
            /**
             * Venue Short
             * @default
             */
            venue_short: string;
            /**
             * Volume
             * @default
             */
            volume: string;
            /**
             * Issue
             * @default
             */
            issue: string;
            /**
             * Pages
             * @default
             */
            pages: string;
            /**
             * Article Number
             * @default
             */
            article_number: string;
            /** Edition */
            edition?: number | null;
            /**
             * Publisher
             * @default
             */
            publisher: string;
            /**
             * Place
             * @default
             */
            place: string;
            /**
             * Number
             * @default
             */
            number: string;
            /**
             * Label
             * @default
             */
            label: string;
            /**
             * Event
             * @default
             */
            event: string;
            /**
             * Event Place
             * @default
             */
            event_place: string;
            /**
             * Doi
             * @default
             */
            doi: string;
            /**
             * Url
             * @default
             */
            url: string;
            /** Accessed */
            accessed?: string | null;
            /** Abstract */
            abstract?: string | null;
            /** Open Copy */
            open_copy?: string | null;
            /** Retracted */
            retracted?: boolean | null;
            /**
             * Countries
             * @default []
             */
            countries: string[];
            /**
             * Records
             * @default {}
             */
            records: {
                [key: string]: string;
            };
            /**
             * Sources
             * @default {}
             */
            sources: {
                [key: string]: "openalex" | "crossref" | "semantic_scholar";
            };
        };
        /** Written */
        Written: {
            /** Text */
            text: string;
        };
        /** WrittenAdded */
        WrittenAdded: {
            /** Added */
            added: number;
            /** Already */
            already: number;
            /** Unreadable */
            unreadable: string[];
        };
        /**
         * WrittenRule
         * @description One rule as the Rulebook keeps it, with its proof.
         */
        WrittenRule: {
            /** Key */
            key: string;
            /**
             * Applies To
             * @enum {string}
             */
            applies_to: "all" | "proposal" | "dissertation" | "undergraduate" | "masters" | "phd";
            /** Value */
            value: unknown;
            /** Source Url */
            source_url?: string | null;
            source_page?: components["schemas"]["Words"] | null;
            source_words?: components["schemas"]["Words"] | null;
            /** Document Year */
            document_year?: number | null;
            /**
             * Checked On
             * Format: date
             */
            checked_on: string;
        };
        /** WrittenRules */
        WrittenRules: {
            /** Rules */
            rules: components["schemas"]["WrittenRule"][];
        };
        /** LinkShown */
        modules__documents__file_schemas__LinkShown: {
            /** Url */
            url: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
        };
        /**
         * LinkShown
         * @description `from` depends on `to`.
         */
        modules__research__schemas__LinkShown: {
            /** Id */
            id: string | null;
            /**
             * From Id
             * Format: uuid
             */
            from_id: string;
            /**
             * To Id
             * Format: uuid
             */
            to_id: string;
            /**
             * Relation
             * @enum {string}
             */
            relation: "supports" | "answers" | "tests" | "measures" | "uses" | "addresses" | "contradicts" | "concludes";
            /**
             * Status
             * @enum {string}
             */
            status: "suggested" | "confirmed";
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    sign_up_api_v1_auth_sign_up_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SignUp"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Message"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    send_again_api_v1_auth_confirm_email_resend_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EmailOnly"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Message"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    confirm_email_api_v1_auth_confirm_email_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TokenAndPassword"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SignInResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sign_in_api_v1_auth_sign_in_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SignInBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SignInResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ask_for_reset_api_v1_auth_password_reset_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EmailOnly"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Message"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    finish_reset_api_v1_auth_password_reset_finish_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TokenAndPassword"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Message"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    refresh_api_v1_auth_refresh_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    sign_out_api_v1_auth_sign_out_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    sign_out_everywhere_api_v1_auth_sign_out_everywhere_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    me_api_v1_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Me"];
                };
            };
        };
    };
    start_two_step_api_v1_auth_two_step_start_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PasswordOnly"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TwoStepStart"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    turn_on_two_step_api_v1_auth_two_step_turn_on_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Code"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecoveryCodes"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    new_recovery_codes_api_v1_auth_two_step_new_codes_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Code"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecoveryCodes"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    enter_code_api_v1_auth_two_step_enter_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Code"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Me"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sweep_jobs_api_internal_sweep_jobs_post: {
        parameters: {
            query?: never;
            header?: {
                "x-schedule-secret"?: string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Message"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    live_api_live_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Message"];
                };
            };
        };
    };
    health_api_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Message"];
                };
            };
        };
    };
    mine_api_v1_me_ai_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MyAi"];
                };
            };
        };
    };
    my_service_api_v1_me_service_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Service"];
                };
            };
        };
    };
    join_api_v1_sync_join_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Join"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Joined"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    me_api_v1_sync_me_get: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WhoAmI"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    form_api_v1_sync_forms__form_id__get: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string;
            };
            path: {
                form_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PhoneFormShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    send_api_v1_sync_records_post: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Batch"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BatchAnswer"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    standing_api_v1_sync_records_standing_post: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AskStanding"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Standings"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ask_upload_api_v1_sync_media_post: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AskUpload"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MediaAnswer"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    confirm_api_v1_sync_media_confirm_post: {
        parameters: {
            query?: never;
            header?: {
                authorization?: string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MediaName"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MediaAnswer"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    mine_api_v1_projects_get: {
        parameters: {
            query?: {
                cursor?: string | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    make_api_v1_projects_post: {
        parameters: {
            query?: never;
            header?: {
                "idempotency-key"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewProject"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    one_api_v1_projects__project_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_api_v1_projects__project_id__files_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FileList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ask_api_v1_projects__project_id__files_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewFile"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FileAsked"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_api_v1_projects__project_id__files__file_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                file_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FileShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    complete_api_v1_projects__project_id__files__file_id__complete_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                file_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FileShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    download_api_v1_projects__project_id__files__file_id__download_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                file_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["modules__documents__file_schemas__LinkShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    picture_api_v1_projects__project_id__pictures__picture_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                picture_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            307: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_api_v1_projects__project_id__documents_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    make_api_v1_projects__project_id__documents_post: {
        parameters: {
            query?: never;
            header?: {
                "Idempotency-Key"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewDocument"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_api_v1_projects__project_id__documents__document_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentOpened"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_api_v1_projects__project_id__documents__document_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DocumentChanges"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    confirm_api_v1_projects__project_id__documents__document_id__confirm_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_section_api_v1_projects__project_id__documents__document_id__sections_post: {
        parameters: {
            query?: never;
            header?: {
                "Idempotency-Key"?: string | null;
            };
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewSection"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SectionShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_section_api_v1_projects__project_id__documents__document_id__sections__section_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                section_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SectionShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    write_section_api_v1_projects__project_id__documents__document_id__sections__section_id__put: {
        parameters: {
            query?: never;
            header: {
                "If-Match": number;
            };
            path: {
                document_id: string;
                section_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SectionText"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SectionShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_section_api_v1_projects__project_id__documents__document_id__sections__section_id__delete: {
        parameters: {
            query?: never;
            header: {
                "If-Match": number;
            };
            path: {
                document_id: string;
                section_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SectionLine"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    looks_right_api_v1_projects__project_id__documents__document_id__sections__section_id__looks_right_post: {
        parameters: {
            query?: never;
            header: {
                "If-Match": number;
            };
            path: {
                document_id: string;
                section_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SectionLine"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    move_section_api_v1_projects__project_id__documents__document_id__sections__section_id__move_post: {
        parameters: {
            query?: never;
            header: {
                "If-Match": number;
            };
            path: {
                document_id: string;
                section_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Move"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SectionLine"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    split_section_api_v1_projects__project_id__documents__document_id__sections__section_id__split_post: {
        parameters: {
            query?: never;
            header: {
                "If-Match": number;
            };
            path: {
                document_id: string;
                section_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Split"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SectionLine"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    join_section_api_v1_projects__project_id__documents__document_id__sections__section_id__join_post: {
        parameters: {
            query?: never;
            header: {
                "If-Match": number;
            };
            path: {
                document_id: string;
                section_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SectionLine"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    versions_api_v1_projects__project_id__documents__document_id__versions_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VersionList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_version_api_v1_projects__project_id__documents__document_id__versions_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewVersion"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VersionShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    version_api_v1_projects__project_id__documents__document_id__versions__version_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                version_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VersionOpened"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    bring_back_api_v1_projects__project_id__documents__document_id__versions__version_id__bring_back_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                version_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VersionShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    schools_api_v1_schools_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SchoolList"];
                };
            };
        };
    };
    show_api_v1_projects__project_id__rules_get: {
        parameters: {
            query?: {
                kind?: "proposal" | "dissertation";
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RulesShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    choose_school_api_v1_projects__project_id__rules_school_put: {
        parameters: {
            query?: {
                kind?: "proposal" | "dissertation";
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChooseSchool"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RulesShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    choose_level_api_v1_projects__project_id__rules_level_put: {
        parameters: {
            query?: {
                kind?: "proposal" | "dissertation";
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChooseLevel"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RulesShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    accept_newer_api_v1_projects__project_id__rules_accept_newer_post: {
        parameters: {
            query?: {
                kind?: "proposal" | "dissertation";
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RulesShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_own_api_v1_projects__project_id__rules_own__key__put: {
        parameters: {
            query?: {
                kind?: "proposal" | "dissertation";
            };
            header?: never;
            path: {
                key: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewOwnRule"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RulesShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_own_api_v1_projects__project_id__rules_own__key__delete: {
        parameters: {
            query?: {
                applies_to?: "all" | "proposal" | "dissertation";
                kind?: "proposal" | "dissertation";
            };
            header?: never;
            path: {
                key: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RulesShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_api_v1_projects__project_id__documents__document_id__exports_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExportList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    make_api_v1_projects__project_id__documents__document_id__exports_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExportShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_api_v1_projects__project_id__exports__export_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                export_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExportShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    download_api_v1_projects__project_id__exports__export_id___type__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                export_id: string;
                type: "docx" | "pdf";
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExportLink"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_records_api_v1_projects__project_id__record_exports_get: {
        parameters: {
            query?: {
                form?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecordExportList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    make_records_api_v1_projects__project_id__record_exports_post: {
        parameters: {
            query?: never;
            header?: {
                "Idempotency-Key"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AskRecords"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecordExportShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_records_api_v1_projects__project_id__record_exports__record_export_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                record_export_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecordExportShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    download_records_api_v1_projects__project_id__record_exports__record_export_id__download_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                record_export_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExportLink"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_response_api_v1_projects__project_id__documents__document_id__responses_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ResponseList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    make_response_api_v1_projects__project_id__documents__document_id__responses_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ResponseShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_response_api_v1_projects__project_id__responses__response_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                response_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ResponseShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    download_response_api_v1_projects__project_id__responses__response_id___which___type__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                response_id: string;
                which: "table" | "changes";
                type: "docx" | "pdf";
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExportLink"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_api_v1_projects__project_id__documents__document_id__mission_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MissionShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    finish_api_v1_projects__project_id__documents__document_id__mission_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MissionShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    operation_map_api_v1_projects__project_id__research_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperationMap"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_api_v1_projects__project_id__research_post: {
        parameters: {
            query?: never;
            header?: {
                "Idempotency-Key"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewComponent"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ComponentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    affected_api_v1_projects__project_id__research__part_id__affected_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                part_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Affected"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_api_v1_projects__project_id__research__part_id__put: {
        parameters: {
            query?: never;
            header: {
                "If-Match": number;
            };
            path: {
                part_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ComponentText"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ComponentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_api_v1_projects__project_id__research__part_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                part_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    confirm_api_v1_projects__project_id__research__part_id__confirm_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                part_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ComponentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    join_api_v1_projects__project_id__research_links_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewLink"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperationMap"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    part_ways_api_v1_projects__project_id__research_links__link_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                link_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperationMap"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    looked_api_v1_projects__project_id__research_looked_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Looked"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperationMap"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_api_v1_projects__project_id__solutions_get: {
        parameters: {
            query?: {
                issue_id?: string | null;
                feedback_item_id?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_api_v1_projects__project_id__solutions__solution_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                solution_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    edit_api_v1_projects__project_id__solutions__solution_id__changes__change_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                solution_id: string;
                change_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Edited"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    approve_api_v1_projects__project_id__solutions__solution_id__approve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                solution_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reject_api_v1_projects__project_id__solutions__solution_id__reject_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                solution_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Rejected"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    undo_api_v1_projects__project_id__solutions__solution_id__undo_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                solution_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Undo"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_api_v1_projects__project_id__documents__document_id__recon_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Recon"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_api_v1_projects__project_id__documents__document_id__recon_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Recon"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    resolve_api_v1_projects__project_id__issues__issue_id__resolve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                issue_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reopen_api_v1_projects__project_id__issues__issue_id__reopen_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                issue_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    solve_api_v1_projects__project_id__issues__issue_id__solution_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                issue_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_api_v1_projects__project_id__documents__document_id__inspection_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Inspection"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_api_v1_projects__project_id__documents__document_id__inspection_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Inspection"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_api_v1_projects__project_id__orders_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Orders"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_api_v1_projects__project_id__orders_post: {
        parameters: {
            query?: never;
            header?: {
                "Idempotency-Key"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewComments"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Orders"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_api_v1_projects__project_id__orders__comment_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                comment_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommentWithChanges"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_api_v1_projects__project_id__orders__comment_id__put: {
        parameters: {
            query?: never;
            header: {
                "If-Match": number;
            };
            path: {
                comment_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CommentText"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    separate_api_v1_projects__project_id__orders_separate_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Pasted"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Separated"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    resolve_api_v1_projects__project_id__orders__comment_id__resolve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                comment_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reopen_api_v1_projects__project_id__orders__comment_id__reopen_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                comment_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    solve_api_v1_projects__project_id__documents__document_id__orders__comment_id__solution_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                comment_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    methods_api_v1_projects__project_id__analysis_methods_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MethodShown"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    suggest_api_v1_projects__project_id__analysis_methods_suggest_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Question"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Suggested"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_api_v1_projects__project_id__analysis_plans_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Plans"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    make_api_v1_projects__project_id__analysis_plans_post: {
        parameters: {
            query?: never;
            header?: {
                "Idempotency-Key"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_api_v1_projects__project_id__analysis_plans__plan_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                plan_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    write_api_v1_projects__project_id__analysis_plans__plan_id__put: {
        parameters: {
            query?: never;
            header: {
                "If-Match": number;
            };
            path: {
                plan_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PlanText"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_step_api_v1_projects__project_id__analysis_plans__plan_id__steps_post: {
        parameters: {
            query?: never;
            header?: {
                "Idempotency-Key"?: string | null;
            };
            path: {
                plan_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StepText"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_step_api_v1_projects__project_id__analysis_plans__plan_id__steps__step_id__put: {
        parameters: {
            query?: never;
            header: {
                "If-Match": number;
            };
            path: {
                plan_id: string;
                step_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StepText"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_step_api_v1_projects__project_id__analysis_plans__plan_id__steps__step_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                plan_id: string;
                step_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    lock_api_v1_projects__project_id__analysis_plans__plan_id__lock_post: {
        parameters: {
            query?: never;
            header: {
                "If-Match": number;
            };
            path: {
                plan_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Lock"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sizes_kept_api_v1_projects__project_id__sample_size_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SampleSizes"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    keep_size_api_v1_projects__project_id__sample_size_post: {
        parameters: {
            query?: never;
            header?: {
                "Idempotency-Key"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SampleSizeKept"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SampleSizeShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    calculate_api_v1_projects__project_id__sample_size_calculate_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SampleSizeAsked"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Calculation"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_api_v1_projects__project_id__references_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Library"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_api_v1_projects__project_id__references_post: {
        parameters: {
            query?: never;
            header?: {
                "Idempotency-Key"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewReference"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReferenceShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    search_api_v1_projects__project_id__references_search_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Search"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Found"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_written_api_v1_projects__project_id__references_written_post: {
        parameters: {
            query?: never;
            header?: {
                "Idempotency-Key"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Written"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WrittenAdded"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_api_v1_projects__project_id__references__reference_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                reference_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReferenceShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_api_v1_projects__project_id__references__reference_id__put: {
        parameters: {
            query?: never;
            header: {
                "If-Match": number;
            };
            path: {
                reference_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReferenceText"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReferenceShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_api_v1_projects__project_id__references__reference_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                reference_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    check_api_v1_projects__project_id__references__reference_id__check_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                reference_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReferenceShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    take_real_api_v1_projects__project_id__references__reference_id__take_real_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                reference_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReferenceShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    have_it_api_v1_projects__project_id__references__reference_id__held_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                reference_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Held"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReferenceShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_claim_api_v1_projects__project_id__documents__document_id__claims_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Claims"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    look_of_api_v1_projects__project_id__documents__document_id__sections__section_id__citations_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                section_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SectionCites"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CitesShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    check_claims_api_v1_projects__project_id__documents__document_id__claims_check_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Claims"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    parts_api_v1_projects__project_id__drafts_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DraftPartShown"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    draft_api_v1_projects__project_id__documents__document_id__sections__section_id__draft_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                document_id: string;
                section_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AskedFor"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_api_v1_projects__project_id__instruments_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Instruments"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    make_api_v1_projects__project_id__instruments_post: {
        parameters: {
            query?: never;
            header?: {
                "Idempotency-Key"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewInstrument"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InstrumentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_api_v1_projects__project_id__instruments__instrument_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                instrument_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InstrumentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_api_v1_projects__project_id__instruments__instrument_id__draft_put: {
        parameters: {
            query?: never;
            header: {
                "If-Match": number;
            };
            path: {
                instrument_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DraftText"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InstrumentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_again_api_v1_projects__project_id__instruments__instrument_id__draft_post: {
        parameters: {
            query?: never;
            header?: {
                "Idempotency-Key"?: string | null;
            };
            path: {
                instrument_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InstrumentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    look_over_api_v1_projects__project_id__instruments__instrument_id__draft_check_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                instrument_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FormCheck"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    published_api_v1_projects__project_id__instruments__instrument_id__versions__number__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                instrument_id: string;
                number: number;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublishedShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    publish_api_v1_projects__project_id__instruments__instrument_id__versions__number__publish_post: {
        parameters: {
            query?: never;
            header: {
                "If-Match": number;
            };
            path: {
                instrument_id: string;
                number: number;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InstrumentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_api_v1_projects__project_id__instruments__instrument_id__archive_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                instrument_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InstrumentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    bring_back_api_v1_projects__project_id__instruments__instrument_id__bring_back_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                instrument_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InstrumentShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    operators_api_v1_projects__project_id__operators_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Operators"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_operator_api_v1_projects__project_id__operators_post: {
        parameters: {
            query?: never;
            header?: {
                "Idempotency-Key"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OperatorName"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperatorShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    operator_api_v1_projects__project_id__operators__operator_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                operator_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperatorShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    rename_operator_api_v1_projects__project_id__operators__operator_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                operator_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OperatorName"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperatorShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    make_code_api_v1_projects__project_id__operators__operator_id__code_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                operator_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JoinCode"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    stand_down_api_v1_projects__project_id__operators__operator_id__stand_down_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                operator_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperatorShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    bring_back_api_v1_projects__project_id__operators__operator_id__bring_back_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                operator_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperatorShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    phones_api_v1_projects__project_id__operators__operator_id__phones_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                operator_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Phones"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cut_off_api_v1_projects__project_id__operators__operator_id__phones__phone_id__cut_off_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                operator_id: string;
                phone_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PhoneShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    give_form_api_v1_projects__project_id__operators__operator_id__forms_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                operator_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["GiveForm"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperatorShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    take_back_form_api_v1_projects__project_id__operators__operator_id__forms__instrument_id__take_back_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                operator_id: string;
                instrument_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperatorShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_record_api_v1_projects__project_id__records_get: {
        parameters: {
            query?: {
                form?: string | null;
                operator?: string | null;
                state?: ("new" | "review" | "conflict" | "accepted" | "flagged" | "set_aside") | "waiting" | null;
                cursor?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Records"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    counts_api_v1_projects__project_id__records_counts_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Counts"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    days_api_v1_projects__project_id__records_days_get: {
        parameters: {
            query?: {
                form?: string | null;
                operator?: string | null;
                days?: number;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Days"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    record_api_v1_projects__project_id__records__record_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                record_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecordShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    media_link_api_v1_projects__project_id__records__record_id__media__media_id__download_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                record_id: string;
                media_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MediaOpened"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    identity_api_v1_projects__project_id__records__record_id__identity_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                record_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Identity"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    review_api_v1_projects__project_id__records__record_id__review_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                record_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewReview"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecordShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    choose_api_v1_projects__project_id__records__record_id__choose_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                record_id: string;
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChosenCopy"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecordShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_login_api_v1_hq_logins_get: {
        parameters: {
            query?: {
                search?: string;
                which?: "all" | "failed" | "now";
                person_id?: string | null;
                cursor?: string | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LoginRecords"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    find_people_api_v1_hq_people_get: {
        parameters: {
            query?: {
                search?: string;
                status?: ("active" | "banned" | "removed") | null;
                kind?: ("person" | "operator") | null;
                cursor?: string | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PersonLines"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_person_api_v1_hq_people__person_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PersonShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    projects_of_api_v1_hq_people__person_id__projects_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ban_api_v1_hq_people__person_id__ban_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Ban"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PersonShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    undo_ban_api_v1_hq_people__person_id__undo_ban_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PersonShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_api_v1_hq_people__person_id__remove_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Remove"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PersonShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    undo_remove_api_v1_hq_people__person_id__undo_remove_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PersonShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_admin_api_v1_hq_people__person_id__admin_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SetAdmin"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PersonShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sign_out_api_v1_hq_people__person_id__sign_out_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PersonShown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    send_reset_api_v1_hq_people__person_id__password_reset_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                person_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Message"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    logbook_api_v1_hq_logbook_get: {
        parameters: {
            query?: {
                cursor?: string | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Logbook"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    daily_api_internal_daily_post: {
        parameters: {
            query?: never;
            header?: {
                "x-schedule-secret"?: string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Message"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    tell_owner_api_internal_alert_post: {
        parameters: {
            query?: never;
            header?: {
                "x-schedule-secret"?: string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Message"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    backup_made_api_internal_backup_made_post: {
        parameters: {
            query?: never;
            header?: {
                "x-schedule-secret"?: string;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BackupMade"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Message"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    notices_api_v1_notices_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Notices"];
                };
            };
        };
    };
    announcements_api_v1_announcements_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnnouncementList"];
                };
            };
        };
    };
    my_requests_api_v1_support_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RequestList"];
                };
            };
        };
    };
    ask_for_help_api_v1_support_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AskForHelp"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RequestList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    summary_api_v1_hq_summary_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Summary"];
                };
            };
        };
    };
    show_switches_api_v1_hq_switches_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Switches"];
                };
            };
        };
    };
    turn_api_v1_hq_switches__name__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                name: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SetSwitch"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Switches"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ai_use_api_v1_hq_ai_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiUse"];
                };
            };
        };
    };
    limit_ai_api_v1_hq_ai_limit_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AiLimit"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiUse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    invited_api_v1_hq_invitations_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvitedList"];
                };
            };
        };
    };
    invite_api_v1_hq_invitations_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EmailOnly"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvitedList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    take_back_api_v1_hq_invitations__invitation_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                invitation_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvitedList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_tip_api_v1_hq_tips_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TipList"];
                };
            };
        };
    };
    add_tip_api_v1_hq_tips_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TipText"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TipList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_tip_api_v1_hq_tips__tip_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                tip_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TipText"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TipList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    drop_tip_api_v1_hq_tips__tip_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                tip_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TipList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_announcement_api_v1_hq_announcements_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnnouncementList"];
                };
            };
        };
    };
    announce_api_v1_hq_announcements_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewAnnouncement"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnnouncementList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    end_announcement_api_v1_hq_announcements__announcement_id__end_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                announcement_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnnouncementList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_request_api_v1_hq_support_get: {
        parameters: {
            query?: {
                status?: ("open" | "closed") | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RequestList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    answer_api_v1_hq_support__request_id__answer_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                request_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Answer"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RequestList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    look_at_engine_api_v1_hq_engine_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Engine"];
                };
            };
        };
    };
    try_again_api_v1_hq_jobs__job_id__again_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Engine"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cancel_api_v1_hq_jobs__job_id__cancel_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Engine"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    every_book_api_v1_hq_rules_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RuleBookList"];
                };
            };
        };
    };
    one_book_api_v1_hq_rules__whose__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                whose: "common" | string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RuleBook"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    one_version_api_v1_hq_rule_versions__version_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                version_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WrittenRules"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_school_api_v1_hq_schools_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewSchool"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RuleBook"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_draft_api_v1_hq_rules__whose__draft_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                whose: "common" | string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SaveDraft"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RuleBook"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    drop_draft_api_v1_hq_rules__whose__draft__draft_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                whose: "common" | string;
                draft_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RuleBook"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    publish_api_v1_hq_rules__whose__publish_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                whose: "common" | string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PublishRules"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RuleBook"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}
